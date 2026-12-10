from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
import threading
from .analysis_service import AnalysisAlreadyRunning, build_results_payload, run_analysis
from .models import Claim, ClaimAnalysis
from .serializers import ClaimImageSerializer, ClaimSerializer, DocumentSerializer
from .services import analyze_claim_document, analyze_claim_documents


class ClaimViewSet(ModelViewSet):
    queryset = Claim.objects.prefetch_related("documents", "images")
    serializer_class = ClaimSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=True, methods=["post"], url_path="documents")
    def upload_document(self, request, pk=None):
        claim = self.get_object()
        serializer = DocumentSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(claim=claim)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="images")
    def upload_image(self, request, pk=None):
        claim = self.get_object()
        serializer = ClaimImageSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save(claim=claim)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="submit")
    def submit(self, request, pk=None):
        """Vérifie les pièces obligatoires puis passe le dossier en analyse."""
        claim = self.get_object()
        missing = ClaimSerializer(claim, context={"request": request}).data["missing_documents"]
        if missing:
            return Response(
                {"detail": "Documents obligatoires manquants.", "missing_documents": missing},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not claim.images.exists():
            return Response(
                {"detail": "Au moins une photo du véhicule est requise."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        claim.status = Claim.Status.PROCESSING
        claim.save(update_fields=["status", "updated_at"])

        # Lance l'analyse complète en arrière-plan pour ne pas bloquer la réponse HTTP
        threading.Thread(target=run_analysis, args=(claim,), daemon=True).start()

        return Response(ClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="analyze-documents")
    def analyze_documents(self, request, pk=None):
        """Relance l'analyse de tous les documents du dossier (?force=true pour tout refaire)."""
        claim = self.get_object()
        force = request.query_params.get("force", "false").lower() == "true"
        analyze_claim_documents(claim, force=force)
        return Response(ClaimSerializer(claim, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path=r"documents/(?P<doc_id>\d+)/analyze")
    def analyze_document(self, request, pk=None, doc_id=None):
        """Analyse (ou ré-analyse) un seul document."""
        claim = self.get_object()
        document = get_object_or_404(claim.documents, pk=doc_id)
        analyze_claim_document(document)
        return Response(DocumentSerializer(document, context={"request": request}).data)

    # ---------- analyse complète ----------
    def _run(self, claim, request):
        try:
            run_analysis(claim)
        except AnalysisAlreadyRunning:
            return Response({"detail": "Une analyse est déjà en cours pour ce dossier."}, status=status.HTTP_409_CONFLICT)
        claim.refresh_from_db()
        return Response(build_results_payload(claim, claim.analysis))

    @action(detail=True, methods=["post"], url_path="analyze")
    def analyze(self, request, pk=None):
        """Lance l'analyse complète (documents, photos, contrat, fraude, décision, rapport)."""
        claim = self.get_object()
        if not claim.documents.exists() and not claim.images.exists():
            return Response({"detail": "Le dossier ne contient ni document ni photo."}, status=status.HTTP_400_BAD_REQUEST)
        return self._run(claim, request)

    @action(detail=True, methods=["get"], url_path="status")
    def analysis_status(self, request, pk=None):
        claim = self.get_object()
        analysis = getattr(claim, "analysis", None)
        return Response({
            "claim_id": claim.claim_id,
            "claim_status": claim.status,
            "analysis_status": analysis.run_status if analysis else "NOT_STARTED",
            "decision": analysis.decision if analysis else None,
            "steps": list(claim.audit_logs.values("step", "status", "duration_ms")),
        })

    @action(detail=True, methods=["get"], url_path="results")
    def results(self, request, pk=None):
        claim = self.get_object()
        analysis = getattr(claim, "analysis", None)
        if analysis is None:
            return Response({"detail": "Aucune analyse pour ce dossier."}, status=status.HTTP_404_NOT_FOUND)
        if analysis.run_status == ClaimAnalysis.RunStatus.RUNNING:
            return Response({"detail": "Analyse en cours.", "status": analysis.run_status}, status=status.HTTP_202_ACCEPTED)
        return Response(build_results_payload(claim, analysis))

    @action(detail=True, methods=["get"], url_path="report")
    def report(self, request, pk=None):
        claim = self.get_object()
        analysis = getattr(claim, "analysis", None)
        if analysis is None or not analysis.report_file:
            return Response({"detail": "Rapport indisponible."}, status=status.HTTP_404_NOT_FOUND)
        return FileResponse(analysis.report_file.open("rb"), content_type="application/pdf",
                            as_attachment=True, filename=f"rapport_{claim.claim_id}.pdf")
