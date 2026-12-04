from .jb_plugin import register, unregister

__version__ = "1.0.0"

bl_info = {
    "name": "Jiko Bridge",
    "author": "JIKO",
    "version": (1, 0),
    "blender": (5, 0, 1),
    "location": "View3D > Sidebar > Jiko Bridge",
    "description": "Jiko Bridge",
    "category": "3D View",
    "doc_url": "https://with-jiko.com",
    "tracker_url": "https://t.me/withjiko",
}

__all__ = [
    "__version__",
    "bl_info",
    "register",
    "unregister",
]

if __name__ == "__main__":
    register()
