from enum import Enum
from typing import List, Optional
from pydantic import Field
from .base import SoftDeletedEntity, AuditableEntity, BaseExtendedAttribute
from ...core.base import UniqueId


class TaxonomyRelationType(Enum):
    """Enum representing the type of relation between content and taxonomy terms."""

    PRIMARY = 100
    SECONDARY = 101
    DERIVED = 102


class Taxonomy(SoftDeletedEntity, AuditableEntity):
    """Model representing a taxonomy for categorizing and organizing content."""

    __collection__ = "taxonomies"

    code: str = Field(..., description="Unique taxonomy code (e.g., 'subject', 'tag').")
    name: str = Field(..., description="Human-readable taxonomy name.")
    description: Optional[str] = Field(
        default=None, description="Detailed description of the taxonomy."
    )
    is_hierarchical: bool = Field(
        ...,
        description="Whether it supports parent/child relationships (subjects = true, tags = false).",
    )
    allow_multiple: bool = Field(
        ...,
        description="Whether a content item can have multiple terms from this taxonomy.",
    )
    is_active: bool = Field(
        default=True, description="Indicates if taxonomy is active."
    )

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for Taxonomy model."""

        CODE = "Code"
        NAME = "Name"
        DESCRIPTION = "Description"
        IS_HIERARCHICAL = "IsHierarchical"
        ALLOW_MULTIPLE = "AllowMultiple"
        IS_ACTIVE = "IsActive"

    class I:
        """Identifiers for predefined taxonomies."""

        EXPERT_EXPERTISE = "690ddbbcb0fcf6cbeb1f4221"
        USER_TAG = "690ddbd2a65eb5f7e511a7d4"
        PRODUCT_TAG = "690ddbd9a65eb5f7e511a7d5"

    class C:
        """Codes for predefined taxonomies."""

        EXPERT_EXPERTISE = "expertexpertise"
        USER_TAG = "usertag"
        PRODUCT_TAG = "producttag"


class TaxonomyTerm(SoftDeletedEntity, AuditableEntity):
    """Model representing a term within a taxonomy with hierarchical support."""

    __collection__ = "taxonomyterms"

    taxonomy_id: UniqueId = Field(..., description="Reference to the parent taxonomy.")
    name: str = Field(
        ..., description="Term display name (e.g., 'Cement', 'Construction')."
    )
    description: Optional[str] = Field(
        default=None, description="Detailed description of the taxonomy term."
    )
    parent_id: Optional[UniqueId] = Field(
        default=None, description="Reference to parent term; null means root node."
    )
    language_id: Optional[UniqueId] = Field(
        default=None, description="Reference to language for localized terms."
    )
    ancestor_ids: Optional[List[UniqueId]] = Field(
        default=None,
        description="Array of ancestor nodes for breadcrumb/subtree queries (ordered root→…→parent).",
    )
    depth: Optional[int] = Field(
        default=None, description="Hierarchy depth (root = 0)."
    )
    sort_order: int = Field(
        default=0, description="Manual ordering of nodes within the same level."
    )
    is_active: bool = Field(default=True, description="Term active status.")

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for TaxonomyTerm model."""

        TAXONOMY_ID = "TaxonomyId"
        NAME = "Name"
        DESCRIPTION = "Description"
        PARENT_ID = "ParentId"
        LANGUAGE_ID = "LanguageId"
        ANCESTOR_IDS = "AncestorIds"
        DEPTH = "Depth"
        SORT_ORDER = "SortOrder"
        IS_ACTIVE = "IsActive"


class TaxonomyRelation(SoftDeletedEntity, AuditableEntity):
    """Model representing the relationship between content and taxonomy terms."""

    __collection__ = "taxonomyrelations"

    taxonomy_id: UniqueId = Field(..., description="Reference to the taxonomy.")
    taxonomy_term_id: UniqueId = Field(
        ..., description="Reference to the taxonomy term."
    )
    content_type: str = Field(
        ..., description="Type of content linked (mcq, note, video, etc.)."
    )
    content_id: UniqueId = Field(
        ..., description="Unique identifier of the linked content."
    )
    relation_type_id: int = Field(
        default=TaxonomyRelationType.PRIMARY.value,
        description="Numeric value representing the relation type.",
    )
    weight: int = Field(default=0, description="Sorting or importance weight.")

    @property
    def relation_type(self) -> TaxonomyRelationType:
        """Returns the relation type as a TaxonomyRelationType enum."""
        return TaxonomyRelationType(self.relation_type_id)

    @relation_type.setter
    def relation_type(self, _type: TaxonomyRelationType):
        """Sets the relation type using a TaxonomyRelationType enum."""
        self.relation_type_id = _type.value

    class F(SoftDeletedEntity.F, AuditableEntity.F):
        """Database field names for TaxonomyRelation model."""

        TAXONOMY_ID = "TaxonomyId"
        TAXONOMY_TERM_ID = "TaxonomyTermId"
        CONTENT_TYPE = "ContentType"
        CONTENT_ID = "ContentId"
        RELATION_TYPE_ID = "RelationTypeId"
        WEIGHT = "Weight"

    class CT:
        """Content type constants for TaxonomyRelation model."""

        EXPERT = "expert"
        USER = "user"
        PRODUCT = "product"
        


class TaxonomyTermExtendedAttribute(BaseExtendedAttribute):
    """Model representing extended attributes for taxonomy entities."""

    __collection__ = "taxonomytermextendedattributes"

    class Keys:
        """Keys for TaxonomyTermExtendedAttribute model."""

        pass
