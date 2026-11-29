"""Tag `certificates`: the certificate list and one certificate with its signed body (SPEC 15.2)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from onepledge_bank_agent.application.read_models import CertificateFilter
from onepledge_bank_agent.domain.access_policy import Operation
from onepledge_bank_agent.interface.http import documents
from onepledge_bank_agent.interface.http.dependencies import caller_of
from onepledge_bank_agent.interface.http.query import path_id
from onepledge_bank_agent.interface.http.routing import answers, document, no_parameters, paged
from onepledge_bank_agent.interface.services import ApiServices

TAG = "certificates"


def add_routes(router: APIRouter, services: ApiServices) -> None:
    """Add the routes of the tag to the app's router."""
    reads = services.reads

    @router.get(
        "/v1/certificates",
        tags=[TAG],
        operation_id="listCertificates",
        responses=answers(401, 403, 422),
        dependencies=[Depends(caller_of(services, Operation.LIST_CERTIFICATES))],
    )
    def list_certificates(request: Request) -> JSONResponse:
        query = paged(request, "submission_id", "verified")
        where = CertificateFilter(query.uuid("submission_id"), query.boolean("verified"))
        window = query.window()
        query.finish()
        return document(documents.page(reads.certificates.execute(where, window), documents.certificate))

    @router.get(
        "/v1/certificates/{certificate_id}",
        tags=[TAG],
        operation_id="getCertificate",
        responses=answers(401, 403, 404, 422),
        dependencies=[Depends(caller_of(services, Operation.GET_CERTIFICATE))],
    )
    def get_certificate(certificate_id: str, request: Request) -> JSONResponse:
        no_parameters(request)
        found = reads.certificate.execute(path_id(certificate_id, "certificate_id"))
        return document(documents.certificate_detail(found))
