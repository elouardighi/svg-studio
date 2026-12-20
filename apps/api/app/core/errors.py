from fastapi import HTTPException, status


class AppError(HTTPException):
    def __init__(self, status_code: int, detail: str, code: str | None = None):
        super().__init__(status_code=status_code, detail=detail)
        self.code = code


def not_found(what: str = "Resource") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, f"{what} not found", "not_found")


def bad_request(detail: str) -> AppError:
    return AppError(status.HTTP_400_BAD_REQUEST, detail, "bad_request")


def forbidden(detail: str = "Not allowed") -> AppError:
    return AppError(status.HTTP_403_FORBIDDEN, detail, "forbidden")


def provider_error(detail: str) -> AppError:
    return AppError(status.HTTP_502_BAD_GATEWAY, detail, "provider_error")
