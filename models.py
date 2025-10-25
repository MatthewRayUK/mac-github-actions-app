
from pydantic import BaseModel

class RepoStatus(BaseModel):
    repo_name: str
    status: str
    workflow_url: str