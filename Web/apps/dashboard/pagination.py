"""Query-preserving pagination metadata for all list pages."""


def pagination_context(request, page):
    filters = request.GET.copy()
    filters.pop("page", None)
    return {
        "page_query": filters.urlencode(),
        "page_filters": [(key, value) for key, values in filters.lists() for value in values],
        "page_numbers": list(page.paginator.get_elided_page_range(page.number, on_each_side=2, on_ends=1)),
    }
