import uuid
from django.db import models
from .validators import validate_document_file, validate_image_file


class Claim(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Brouillon"
        SUBMITTED = "SUBMITTED", "Soumis"
        PROCESSING = "PROCESSING", "En cours d'analyse"
        APPROVED = "APPROVED", "Approuvé"
        REJECTED = "REJECTED", "Rejeté"
        MANUAL_REVIEW = "MANUAL_REVIEW", "Revue manuelle"

    claim_id = models.CharField(max_length=20, unique=True, editable=False)
    policy_number = models.CharField(max_length=50, blank=True)
    accident_date = models.DateField()
    location = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.claim_id:
            last = Claim.objects.order_by("-id").first()
            next_num = (last.id + 1) if last else 1
            self.claim_id = f"CLM-{next_num:03d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return self.claim_id


def document_path(instance, filename):
    return f"claims/{instance.claim.claim_id}/documents/{uuid.uuid4().hex}_{filename}"


def image_path(instance, filename):
    return f"claims/{instance.claim.claim_id}/images/{uuid.uuid4().hex}_{filename}"


class Document(models.Model):
    class DocType(models.TextChoices):
        CLAIM_FORM = "CLAIM_FORM", "Formulaire de déclaration"
        POLICE_REPORT = "POLICE_REPORT", "Constat / rapport de police"
        DRIVER_LICENSE = "DRIVER_LICENSE", "Permis de conduire"
        ID_CARD = "ID_CARD", "Pièce d'identité"
        INSURANCE_POLICY = "INSURANCE_POLICY", "Contrat d'assurance"
        REPAIR_ESTIMATE = "REPAIR_ESTIMATE", "Devis de réparation"
        OTHER = "OTHER", "Autre"

    claim = models.ForeignKey(Claim, related_name="documents", on_delete=models.CASCADE)
    doc_type = models.CharField(max_length=30, choices=DocType.choices, default=DocType.OTHER)
    file = models.FileField(upload_to=document_path, validators=[validate_document_file])
    original_name = models.CharField(max_length=255, blank=True)
    extracted_data = models.JSONField(null=True, blank=True)  # rempli par Document Intelligence
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.original_name and self.file:
            self.original_name = self.file.name
        super().save(*args, **kwargs)


class ClaimImage(models.Model):
    claim = models.ForeignKey(Claim, related_name="images", on_delete=models.CASCADE)
    image = models.ImageField(upload_to=image_path, validators=[validate_image_file])
    annotated_image = models.ImageField(upload_to=image_path, null=True, blank=True)  # YOLOv8
    detections = models.JSONField(null=True, blank=True)  # résultat Vehicle Damage
    uploaded_at = models.DateTimeField(auto_now_add=True)


def report_path(instance, filename):
    return f"claims/{instance.claim.claim_id}/reports/{filename}"


class ClaimAnalysis(models.Model):
    """Résultat complet de l'analyse d'un dossier (consultable sans relancer les modèles IA)."""

    class RunStatus(models.TextChoices):
        RUNNING = "RUNNING", "En cours"
        COMPLETED = "COMPLETED", "Terminée"
        FAILED = "FAILED", "Échec"

    claim = models.OneToOneField(Claim, related_name="analysis", on_delete=models.CASCADE)
    run_status = models.CharField(max_length=12, choices=RunStatus.choices, default=RunStatus.RUNNING)
    document_result = models.JSONField(default=dict)
    damage_result = models.JSONField(default=dict)
    policy_result = models.JSONField(default=dict)
    fraud_result = models.JSONField(default=dict)
    decision = models.CharField(max_length=20, default="PENDING")
    decision_details = models.JSONField(default=dict)
    explanation = models.JSONField(default=list)
    report_file = models.FileField(upload_to=report_path, null=True, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class AuditLog(models.Model):
    """Trace de chaque étape du traitement (service, statut, durée, erreur)."""

    claim = models.ForeignKey(Claim, related_name="audit_logs", on_delete=models.CASCADE)
    step = models.CharField(max_length=60)
    status = models.CharField(max_length=10)
    duration_ms = models.PositiveIntegerField(default=0)
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
