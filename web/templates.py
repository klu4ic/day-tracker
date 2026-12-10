import json

from fastapi.templating import Jinja2Templates

from auth import is_configured
from web.static import compute_static_version

# Changes automatically whenever any static file changes, so browsers drop cached copies.
STATIC_VERSION = compute_static_version()


def create_templates() -> Jinja2Templates:
    templates = Jinja2Templates(
        directory="templates",
        context_processors=[lambda request: {
            "is_configured": is_configured(),
            "root_path": request.scope.get("root_path", ""),
            "static_version": STATIC_VERSION,
        }],
    )
    templates.env.filters["tojson"] = lambda value: json.dumps(value, ensure_ascii=False)
    return templates
