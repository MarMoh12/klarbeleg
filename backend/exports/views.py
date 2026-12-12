from decimal import Decimal

from django.http import FileResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.request import Request
from rest_framework.response import Response

from exports import datev
from exports.models import Export
from exports.serializers import CreateExportSerializer, ExportSerializer, ReadySerializer
from exports.services import ExportError, create_export, ensure_file, exportable
from workspaces.access import CanExport, WorkspaceScoped, current_user


class ExportViewSet(WorkspaceScoped, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Export.objects.select_related("created_by", "repeat_of").prefetch_related("invoices")
    serializer_class = ExportSerializer
    permission_classes = [CanExport]
    pagination_class = None

    @extend_schema(responses=ReadySerializer)
    @action(detail=False, methods=["get"])
    def ready(self, request: Request) -> Response:
        """Was beim nächsten Export dabei wäre und was für das DATEV-Format noch fehlt."""
        invoices = exportable(self.workspace)
        problems = [
            {"invoice": invoice.pk, "number": invoice.number, "missing": missing}
            for invoice in invoices
            if (missing := datev.problems(invoice))
        ]
        settings_missing = not (self.workspace.datev_consultant and self.workspace.datev_client)
        data = {
            "count": len(invoices),
            "total": sum((invoice.gross_amount or Decimal(0) for invoice in invoices), Decimal(0)),
            "datev_ready": bool(invoices) and not problems and not settings_missing,
            "datev_settings_missing": settings_missing,
            "problems": problems,
        }
        return Response(ReadySerializer(data).data)

    @extend_schema(request=CreateExportSerializer, responses={201: ExportSerializer})
    def create(self, request: Request) -> Response:
        serializer = CreateExportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            export = create_export(self.workspace, current_user(request), serializer.validated_data["format"])
        except ExportError as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(ExportSerializer(export).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={201: ExportSerializer})
    @action(detail=True, methods=["post"])
    def repeat(self, request: Request, pk: str) -> Response:
        """Dieselben Rechnungen noch einmal exportieren, sichtbar als Wiederholung gekennzeichnet."""
        original = self.get_object()
        try:
            export = create_export(self.workspace, current_user(request), original.format, repeat_of=original)
        except ExportError as error:
            raise ValidationError({"detail": str(error)}) from error
        return Response(ExportSerializer(export).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={(200, "application/zip"): OpenApiTypes.BINARY})
    @action(detail=True, methods=["get"])
    def download(self, request: Request, pk: str) -> FileResponse:
        export = self.get_object()
        return FileResponse(
            open(ensure_file(export), "rb"),
            as_attachment=True,
            filename=export.filename,
            content_type="application/zip",
        )
