from rest_framework.views import exception_handler


def mzansi_exception_handler(
    exc,
    context,
):
    response = exception_handler(
        exc,
        context,
    )

    if response is None:
        return None

    original_data = response.data

    if isinstance(
        original_data,
        dict,
    ):
        message = (
            original_data.get("detail")
            or "Request validation failed."
        )
    else:
        message = "Request failed."

    response.data = {
        "error": {
            "status": response.status_code,
            "message": str(message),
            "details": original_data,
        }
    }

    return response