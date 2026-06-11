from dataclasses import dataclass
import re

from db_client_api.schemas.connection import DatabaseType


DANGEROUS_KEYWORDS = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|merge|call|exec|execute|copy|lock|analyze|vacuum|do)\b",
    re.IGNORECASE,
)
DANGEROUS_FUNCTIONS = re.compile(
    r"\b(pg_sleep|pg_terminate_backend|pg_cancel_backend|dblink_exec|lo_import|lo_export)\b",
    re.IGNORECASE,
)


@dataclass(slots=True)
class SQLToken:
    word: str
    start: int
    end: int


@dataclass(slots=True)
class ValidatedQuery:
    original_sql: str
    normalized_sql: str
    limit_applied: bool
    row_limit: int


class SQLValidationError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))


def _mask_literals_and_comments(sql: str) -> str:
    characters = list(sql)
    length = len(sql)
    index = 0
    state = "normal"

    while index < length:
        if state == "normal":
            if sql.startswith("--", index):
                characters[index] = " "
                if index + 1 < length:
                    characters[index + 1] = " "
                index += 2
                state = "line_comment"
                continue
            if sql.startswith("/*", index):
                characters[index] = " "
                if index + 1 < length:
                    characters[index + 1] = " "
                index += 2
                state = "block_comment"
                continue
            if sql[index] == "'":
                characters[index] = " "
                index += 1
                state = "single_quote"
                continue
            if sql[index] == '"':
                characters[index] = " "
                index += 1
                state = "double_quote"
                continue
            index += 1
            continue

        characters[index] = " "

        if state == "line_comment":
            if sql[index] == "\n":
                state = "normal"
            index += 1
            continue

        if state == "block_comment":
            if sql.startswith("*/", index):
                characters[index] = " "
                if index + 1 < length:
                    characters[index + 1] = " "
                index += 2
                state = "normal"
                continue
            index += 1
            continue

        if state == "single_quote":
            if sql[index] == "'" and index + 1 < length and sql[index + 1] == "'":
                characters[index + 1] = " "
                index += 2
                continue
            if sql[index] == "'":
                state = "normal"
            index += 1
            continue

        if state == "double_quote":
            if sql[index] == '"' and index + 1 < length and sql[index + 1] == '"':
                characters[index + 1] = " "
                index += 2
                continue
            if sql[index] == '"':
                state = "normal"
            index += 1
            continue

    return "".join(characters)


def _top_level_tokens(masked_sql: str) -> list[SQLToken]:
    tokens: list[SQLToken] = []
    depth = 0
    index = 0
    length = len(masked_sql)

    while index < length:
        character = masked_sql[index]
        if character == "(":
            depth += 1
            index += 1
            continue
        if character == ")":
            depth = max(0, depth - 1)
            index += 1
            continue
        if depth == 0 and (character.isalpha() or character == "_"):
            start = index
            index += 1
            while index < length and (masked_sql[index].isalnum() or masked_sql[index] == "_"):
                index += 1
            tokens.append(SQLToken(masked_sql[start:index], start, index))
            continue
        index += 1

    return tokens


def _extract_numeric_value(masked_sql: str, start: int) -> int | None:
    match = re.match(r"\s*(\d+)\b", masked_sql[start:])
    if match is None:
        return None
    return int(match.group(1))


def _extract_fetch_value(masked_sql: str, start: int) -> int | None:
    match = re.match(r"\s+(first|next)\s+(\d+)\s+rows?\s+only\b", masked_sql[start:])
    if match is None:
        return None
    return int(match.group(2))


def _has_select_into(tokens: list[SQLToken]) -> bool:
    select_index = next((index for index, token in enumerate(tokens) if token.word == "select"), None)
    if select_index is None:
        return False

    for token in tokens[select_index + 1 :]:
        if token.word == "from":
            return False
        if token.word == "into":
            return True

    return False


def _inject_postgresql_limit(sql: str, tokens: list[SQLToken], default_limit: int) -> str:
    offset_token = next((token for token in tokens if token.word == "offset"), None)
    if offset_token is None:
        return f"{sql} LIMIT {default_limit}"

    prefix = sql[: offset_token.start].rstrip()
    suffix = sql[offset_token.start :].lstrip()
    return f"{prefix} LIMIT {default_limit} {suffix}"


def _inject_oracle_fetch(sql: str, default_limit: int) -> str:
    return f"{sql} FETCH FIRST {default_limit} ROWS ONLY"


def validate_select_sql(
    sql: str,
    db_type: DatabaseType = "postgresql",
    default_limit: int = 100,
    max_limit: int = 1000,
) -> ValidatedQuery:
    trimmed_sql = sql.strip()
    if not trimmed_sql:
        raise SQLValidationError(["SQL is required."])

    masked_original = _mask_literals_and_comments(trimmed_sql)
    last_non_space = len(masked_original.rstrip()) - 1
    semicolon_positions = [index for index, character in enumerate(masked_original) if character == ";"]

    if semicolon_positions:
        if len(semicolon_positions) > 1 or semicolon_positions[0] != last_non_space:
            raise SQLValidationError(["Multiple SQL statements are not allowed."])
        trimmed_sql = trimmed_sql[: semicolon_positions[0]].rstrip()

    masked_sql = _mask_literals_and_comments(trimmed_sql)
    lowered_sql = masked_sql.lower()
    top_level_tokens = _top_level_tokens(lowered_sql)
    errors: list[str] = []

    if not top_level_tokens:
        errors.append("SQL is required.")
    else:
        if top_level_tokens[0].word not in {"select", "with"}:
            errors.append("Only SELECT queries are allowed.")
        if top_level_tokens[0].word == "with" and not any(
            token.word == "select" for token in top_level_tokens
        ):
            errors.append("WITH queries must end in a SELECT statement.")

    blocked_keywords = sorted({match.group(1).upper() for match in DANGEROUS_KEYWORDS.finditer(lowered_sql)})
    if blocked_keywords:
        errors.append(f"Blocked SQL keyword(s): {', '.join(blocked_keywords)}")

    blocked_functions = sorted(
        {match.group(1) for match in DANGEROUS_FUNCTIONS.finditer(lowered_sql)}
    )
    if blocked_functions:
        errors.append(f"Blocked SQL function(s): {', '.join(blocked_functions)}")

    if _has_select_into(top_level_tokens):
        errors.append("SELECT INTO is not allowed.")

    if errors:
        raise SQLValidationError(errors)

    row_limit: int
    limit_applied = False

    if db_type == "oracle" and any(token.word == "limit" for token in top_level_tokens):
        raise SQLValidationError(["Oracle queries must use FETCH FIRST <n> ROWS ONLY instead of LIMIT."])

    for token in top_level_tokens:
        if token.word == "limit":
            limit_value = _extract_numeric_value(lowered_sql, token.end)
            if limit_value is None:
                raise SQLValidationError(["LIMIT must use a numeric value."])
            if limit_value > max_limit:
                raise SQLValidationError([f"LIMIT must be less than or equal to {max_limit}."])
            row_limit = limit_value
            return ValidatedQuery(
                original_sql=sql,
                normalized_sql=trimmed_sql,
                limit_applied=False,
                row_limit=row_limit,
            )
        if token.word == "fetch":
            fetch_value = _extract_fetch_value(lowered_sql, token.end)
            if fetch_value is None:
                raise SQLValidationError(["FETCH must use FETCH FIRST <n> ROWS ONLY."])
            if fetch_value > max_limit:
                raise SQLValidationError([f"FETCH size must be less than or equal to {max_limit}."])
            row_limit = fetch_value
            return ValidatedQuery(
                original_sql=sql,
                normalized_sql=trimmed_sql,
                limit_applied=False,
                row_limit=row_limit,
            )

    if db_type == "oracle":
        normalized_sql = _inject_oracle_fetch(trimmed_sql, default_limit)
    else:
        normalized_sql = _inject_postgresql_limit(trimmed_sql, top_level_tokens, default_limit)
    limit_applied = True
    row_limit = default_limit

    return ValidatedQuery(
        original_sql=sql,
        normalized_sql=normalized_sql,
        limit_applied=limit_applied,
        row_limit=row_limit,
    )
