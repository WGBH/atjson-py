import shutil
import subprocess
from typing import Literal

from pydantic import BaseModel


class ATJSON(BaseModel):
    content: str
    annotations: list[dict] = []
    contentType: Literal["application/vnd.atjson+offset"] = (
        "application/vnd.atjson+offset"
    )


def html_to_atjson(html: str) -> ATJSON | None:
    if not html:
        return None

    html_to_atjson_bin: str | None = shutil.which("html-to-atjson")
    if html_to_atjson_bin is None:
        raise RuntimeError("cannot find html-to-atjson binary")

    output = subprocess.run(
        [html_to_atjson_bin, html],
        capture_output=True,
        text=True,
        check=True,
    )
    return ATJSON.model_validate_json(output.stdout)
