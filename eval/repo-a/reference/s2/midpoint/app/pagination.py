from dataclasses import dataclass

from fastapi import Query


@dataclass
class Page:
    limit: int
    offset: int

    def wrap(self, items: list, total: int) -> dict:
        return {"items": items, "total": total, "limit": self.limit, "offset": self.offset}


def page_params(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)) -> Page:
    return Page(limit, offset)
