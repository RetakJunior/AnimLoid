"""AnimLoid GUI Module."""

__all__ = ["AnimLoidApp", "run_gui"]


def __getattr__(name: str):
    if name in ("AnimLoidApp", "run_gui"):
        from weeb_cli.gui import app
        return getattr(app, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
