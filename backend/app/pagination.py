"""Pagination helpers."""

from shared.constants import DEFAULT_PAGE_SIZE, MAX_PAGE_SIZE


def clamp_page(page: int, page_size: int) -> tuple[int, int]:
    page = max(1, page)
    page_size = min(MAX_PAGE_SIZE, max(1, page_size or DEFAULT_PAGE_SIZE))
    return page, page_size
