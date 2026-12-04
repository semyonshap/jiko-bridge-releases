from .jb_plugin import registerJikoBridge

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "registerJikoBridge",
]

if __name__ == "__main__":
    registerJikoBridge()
