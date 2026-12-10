from datetime import date
from rest_framework import serializers
from .models import Claim, ClaimImage, Document

REQUIRED_DOCUMENTS = {Document.DocType.CLAIM_FORM}  # à adapter aux règles du challenge


class DocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Document
        fields = ["id", "doc_type", "file", "original_name", "extracted_data", "uploaded_at"]
        read_only_fields = ["id", "original_name", "extracted_data", "uploaded_at"]


class ClaimImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimImage
        fields = ["id", "image", "annotated_image", "detections", "uploaded_at"]
        read_only_fields = ["id", "annotated_image", "detections", "uploaded_at"]


class ClaimSerializer(serializers.ModelSerializer):
    documents = DocumentSerializer(many=True, read_only=True)
    images = ClaimImageSerializer(many=True, read_only=True)
    missing_documents = serializers.SerializerMethodField()

    class Meta:
        model = Claim
        fields = [
            "id", "claim_id", "policy_number", "accident_date", "location",
            "description", "status", "created_at", "updated_at",
            "documents", "images", "missing_documents",
        ]
        read_only_fields = ["id", "claim_id", "status", "created_at", "updated_at"]

    def validate_accident_date(self, value):
        if value > date.today():
            raise serializers.ValidationError("La date de l'accident ne peut pas être dans le futur.")
        return value

    def get_missing_documents(self, obj):
        present = set(obj.documents.values_list("doc_type", flat=True))
        return sorted(REQUIRED_DOCUMENTS - present)
