def delete_uploaded_file_safely(
    *,
    storage,
    name,
):
    if not name:
        return

    try:
        storage.delete(
            name
        )
    except Exception:
        # Compensation must never hide the
        # original database/service exception.
        pass