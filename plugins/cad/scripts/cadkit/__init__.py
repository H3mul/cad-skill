"""cadkit: naming/versioning registry + compact trimesh review/introspection for build123d projects."""
from .naming import NamingError, format_name, parse_name
from .registry import Entry, Registry, frozen

__all__ = ["Registry", "Entry", "frozen", "format_name", "parse_name", "NamingError"]
