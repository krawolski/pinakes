"""Non-work records the analysis tools return: OA locations, journal facts, retractions, counts."""

from __future__ import annotations

from pydantic import BaseModel, Field

VERSION_OF_RECORD = "publishedVersion"


class OaLocation(BaseModel):
    provider: str
    url: str | None = None
    pdf_url: str | None = None
    version: str | None = Field(None, description="publishedVersion | acceptedVersion | submittedVersion")
    license: str | None = None
    source: str | None = Field(None, description="repository or journal hosting the copy")
    first_author: str | None = Field(None, description="first author of the record this copy belongs to")
    author_check: str = Field("not_checked", description="match | mismatch | not_checked")

    @property
    def is_version_of_record(self) -> bool | None:
        return None if self.version is None else self.version == VERSION_OF_RECORD


class Price(BaseModel):
    amount: float
    currency: str


class JournalFacts(BaseModel):
    provider: str
    name: str | None = None
    issns: list[str] = Field(default_factory=list)
    publisher: str | None = None
    is_oa: bool | None = None
    in_doaj: bool | None = None
    apc: list[Price] = Field(default_factory=list)
    has_apc: bool | None = None
    licenses: list[str] = Field(default_factory=list)
    oa_since: int | None = None
    works_count: int | None = None
    homepage: str | None = None


class RetractionNotice(BaseModel):
    kind: str = Field(description="retraction | withdrawal | removal | correction | erratum | ...")
    notice_doi: str | None = None
    date: str | None = None
    source: str | None = Field(None, description="publisher | retraction-watch | ...")


class RetractionReport(BaseModel):
    provider: str
    retracted: bool | None = Field(description="True: provider says retracted; None: no statement")
    notices: list[RetractionNotice] = Field(default_factory=list)


class FacetCount(BaseModel):
    key: str
    label: str | None = None
    count: int
