"""AST rewrites and visitors applied to modules before they are emitted."""

from .transform.annotations import AnnotationsTransform
from .transform.definition_docstrings import DefinitionDocstringsTransform
from .transform.flatten import FlattenTransform
from .transform.hoist import HoistTransform
from .transform.imports import ImportsTransform
from .transform.main_guards import InlineMainGuardsTransform
from .transform.metadata import MetadataTransform
from .transform.module_docstring import ModuleDocstringTransform
from .transform.rename import RenameTransform
from .transform.type_checking import TypeCheckingTransform
from .utils import make_module
from .visitor.binding import BindingVisitor
from .visitor.forbidden import ForbiddenVisitor

__all__ = [
    "AnnotationsTransform",
    "BindingVisitor",
    "DefinitionDocstringsTransform",
    "FlattenTransform",
    "ForbiddenVisitor",
    "HoistTransform",
    "ImportsTransform",
    "InlineMainGuardsTransform",
    "MetadataTransform",
    "ModuleDocstringTransform",
    "RenameTransform",
    "TypeCheckingTransform",
    "make_module",
]
