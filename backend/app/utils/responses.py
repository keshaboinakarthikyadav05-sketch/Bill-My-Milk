from flask import jsonify


def success_response(data=None, message: str | None = None, status_code: int = 200, meta: dict | None = None):
    payload: dict = {"success": True}
    if message:
        payload["message"] = message
    if data is not None:
        payload["data"] = data
    if meta is not None:
        payload["meta"] = meta
    return jsonify(payload), status_code


def error_response(
    message: str,
    status_code: int = 400,
    code: str = "BAD_REQUEST",
    details: dict | list | None = None,
):
    payload: dict = {
        "success": False,
        "error": message,
        "code": code,
    }
    if details is not None:
        payload["details"] = details
    return jsonify(payload), status_code


def paginate_query(query, page: int = 1, per_page: int = 20, max_per_page: int = 100):
    page = max(1, page)
    per_page = max(1, min(per_page, max_per_page))
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    meta = {
        "page": pagination.page,
        "per_page": pagination.per_page,
        "total": pagination.total,
        "pages": pagination.pages,
        "has_next": pagination.has_next,
        "has_prev": pagination.has_prev,
    }
    return pagination.items, meta
