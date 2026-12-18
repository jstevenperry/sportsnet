"""Administrative endpoints for season data downloads."""

from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from sportsnet.application.data_download import ActiveDownloadJobError, DownloadService


def create_admin_router(downloads: DownloadService) -> APIRouter:
    router = APIRouter(prefix="/admin", tags=["admin"])

    @router.post("/downloads", status_code=202, response_model=None)
    def start_download(
        sport: Annotated[str, Query(pattern=r"^[A-Za-z]+$", max_length=16)],
        season: Annotated[
            str,
            Query(
                min_length=1,
                max_length=200,
                description="Comma-separated years (e.g. 2008,2009) or ALL.",
            ),
        ],
        season_type: Annotated[int, Query(ge=1)] = 2,
    ) -> dict[str, Any] | JSONResponse:
        seasons = downloads.parse_seasons(season)
        try:
            job = downloads.start_seasons(sport, seasons, season_type)
        except ActiveDownloadJobError as error:
            return JSONResponse(
                status_code=409,
                content={
                    "code": "conflict",
                    "message": str(error),
                    "details": {"activeJobId": error.active_job_id},
                },
            )
        return job.to_dict()

    @router.get("/downloads/{job_id}")
    def download_status(job_id: str) -> dict[str, object]:
        return downloads.get(job_id).to_dict()

    return router
