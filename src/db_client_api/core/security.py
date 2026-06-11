import logging
import re
from collections.abc import Iterable


REDACTION_TEXT = "[REDACTED]"
_TRUNCATION_SUFFIX = " ...[truncated]"

_DSN_CREDENTIAL_PATTERN = re.compile(
    r"(?P<scheme>\b[a-z][a-z0-9+.-]*://)(?P<user>[^:/\s]+):(?P<password>[^@\s]+)@",
    re.IGNORECASE,
)
_BEARER_TOKEN_PATTERN = re.compile(
    r"(?P<prefix>\bBearer\s+)(?P<token>[A-Za-z0-9._~+/=-]+)",
    re.IGNORECASE,
)
_ASSIGNMENT_SECRET_PATTERN = re.compile(
    r"(?P<key>\b(?:password|passwd|pwd|api[_-]?key|access[_-]?token|refresh[_-]?token|secret|authorization)\b\s*[:=]\s*)(?P<value>[^\s,;]+)",
    re.IGNORECASE,
)
_JSON_SECRET_PATTERN = re.compile(
    r'(?P<prefix>"(?:password|passwd|pwd|api[_-]?key|access[_-]?token|refresh[_-]?token|secret|authorization)"\s*:\s*")(?P<value>[^"]*)(?P<suffix>")',
    re.IGNORECASE,
)
_SQL_SINGLE_QUOTED_LITERAL_PATTERN = re.compile(r"'(?:''|[^'])*'")
_SQL_DOLLAR_QUOTED_LITERAL_PATTERN = re.compile(r"\$\$.*?\$\$", re.DOTALL)
_AI_METADATA_DEFAULT_PATTERN = re.compile(r"\s+default=.*?(?=\s+comment=|$)", re.IGNORECASE)
_AI_METADATA_COMMENT_PATTERN = re.compile(r"\s+comment=.*$", re.IGNORECASE)


def _truncate_text(value: str, max_length: int) -> str:
    if max_length <= 0 or len(value) <= max_length:
        return value

    truncated_length = max(0, max_length - len(_TRUNCATION_SUFFIX))
    return f"{value[:truncated_length]}{_TRUNCATION_SUFFIX}"


def _contains_secret_assignment(value: str) -> bool:
    return bool(_ASSIGNMENT_SECRET_PATTERN.search(value) or _JSON_SECRET_PATTERN.search(value))


def mask_sensitive_text(value: str) -> str:
    masked = _DSN_CREDENTIAL_PATTERN.sub(
        lambda match: f"{match.group('scheme')}{match.group('user')}:{REDACTION_TEXT}@",
        value,
    )
    masked = _BEARER_TOKEN_PATTERN.sub(
        lambda match: f"{match.group('prefix')}{REDACTION_TEXT}",
        masked,
    )
    masked = _JSON_SECRET_PATTERN.sub(
        lambda match: f"{match.group('prefix')}{REDACTION_TEXT}{match.group('suffix')}",
        masked,
    )
    masked = _ASSIGNMENT_SECRET_PATTERN.sub(
        lambda match: f"{match.group('key')}{REDACTION_TEXT}",
        masked,
    )
    return masked


def sanitize_exception_message(
    exc: Exception,
    *,
    max_length: int = 500,
) -> str:
    message = str(exc) or exc.__class__.__name__
    return _truncate_text(mask_sensitive_text(message), max_length)


def sanitize_error_message(
    message: str,
    *,
    max_length: int = 500,
) -> str:
    return _truncate_text(mask_sensitive_text(message), max_length)


def redact_sql_literals(sql: str) -> str:
    redacted = _SQL_DOLLAR_QUOTED_LITERAL_PATTERN.sub(f"$${REDACTION_TEXT}$$", sql)
    return _SQL_SINGLE_QUOTED_LITERAL_PATTERN.sub(f"'{REDACTION_TEXT}'", redacted)


def sanitize_sql_for_storage(
    sql: str,
    *,
    max_length: int = 4000,
) -> str:
    return _truncate_text(mask_sensitive_text(redact_sql_literals(sql)), max_length)


def sanitize_text_for_ai(
    text: str,
    *,
    max_length: int,
) -> str:
    return _truncate_text(mask_sensitive_text(text.strip()), max_length)


def sanitize_sql_for_ai(
    sql: str,
    *,
    max_length: int = 12000,
) -> str:
    return _truncate_text(mask_sensitive_text(redact_sql_literals(sql.strip())), max_length)


def sanitize_ai_metadata_text(
    text: str,
    *,
    max_length: int = 6000,
    max_lines: int = 80,
) -> str:
    kept_lines: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        if line.lower().startswith("table comment:"):
            continue
        if _contains_secret_assignment(line):
            continue

        line = _AI_METADATA_DEFAULT_PATTERN.sub("", line)
        line = _AI_METADATA_COMMENT_PATTERN.sub("", line)
        line = mask_sensitive_text(line)

        kept_lines.append(line)
        if len(kept_lines) >= max_lines:
            break

    if not kept_lines:
        return "No table or column metadata was provided."

    return _truncate_text("\n".join(kept_lines), max_length)


def sanitize_ai_text_block(
    lines: Iterable[str | None],
    *,
    max_length: int,
) -> str:
    compact_lines = [line.strip() for line in lines if line and line.strip()]
    return sanitize_text_for_ai("\n".join(compact_lines), max_length=max_length)


class SensitiveDataLoggingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = mask_sensitive_text(record.getMessage())
        record.args = ()
        return True


def install_sensitive_data_logging_filter() -> None:
    logger_names = ("", "uvicorn", "uvicorn.error", "uvicorn.access")

    for logger_name in logger_names:
        logger = logging.getLogger(logger_name)
        has_filter = any(isinstance(filter_, SensitiveDataLoggingFilter) for filter_ in logger.filters)
        if not has_filter:
            logger.addFilter(SensitiveDataLoggingFilter())

        for handler in logger.handlers:
            has_handler_filter = any(
                isinstance(filter_, SensitiveDataLoggingFilter) for filter_ in handler.filters
            )
            if not has_handler_filter:
                handler.addFilter(SensitiveDataLoggingFilter())
