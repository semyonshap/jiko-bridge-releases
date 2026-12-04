"""AST rewrites and visitors applied to modules before they are emitted."""

from .transform.annotations import AnnotationsTransform
from .transform.definition_docstrings import DefinitionDocstringsTransform
from .transform.flatten import FlattenTransform
from .transform.hoist import HoistTransform
from .transform.main_guards import InlineMainGuardsTransform
from .transform.metadata import MetadataTransform
from .transform.module_docstring import ModuleDocstringTransform
from .transform.type_checking import TypeCheckingTransform
from .visitor.binding import BindingVisitor
from .visitor.forbidden import ForbiddenConstructs
from .visitor.graph import ModuleGraph

__all__ = [
    "AnnotationsTransform",
    "BindingVisitor",
    "DefinitionDocstringsTransform",
    "FlattenTransform",
    "ForbiddenConstructs",
    "HoistTransform",
    "InlineMainGuardsTransform",
    "MetadataTransform",
    "ModuleDocstringTransform",
    "ModuleGraph",
    "TypeCheckingTransform",
]
