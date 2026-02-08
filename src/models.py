from pydantic import BaseModel, Field
from typing import List

class Relationship(BaseModel):
    source: str = Field(description="The source entity (e.g., 'Microsoft'). Keep it simple.")
    target: str = Field(description="The target entity (e.g., 'Nuclear Energy'). Keep it simple.")
    relation: str = Field(description="The verb phrase describing the link (e.g., 'invested in', 'signed deal with').")
    evidence: str = Field(description="Verbatim quote from the text supporting this relationship.")

class ExtractionResult(BaseModel):
    relationships: List[Relationship] = Field(description="List of extracted relationships found in the text.")

class SearchPlan(BaseModel):
    queries: List[str] = Field(description="List of specific search queries to execute.")

class EntityCluster(BaseModel):
    primary_name: str = Field(description="The most standard/common name for this entity (e.g., 'Microsoft').")
    aliases: List[str] = Field(description="List of other names that refer to this same entity (e.g., 'MSFT', 'Microsoft Corp').")

class EntityResolutionResult(BaseModel):
    clusters: List[EntityCluster] = Field(description="List of entity clusters found in the provided list.")

class EntityClassification(BaseModel):
    entity: str
    type: str = Field(description="Type: PERSON, ORGANIZATION, LOCATION, EVENT, INFRASTRUCTURE, or OTHER")

class ClassificationResult(BaseModel):
    classifications: List[EntityClassification]
