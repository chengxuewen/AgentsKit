"""CodeBuddy adapter (optional; skeleton).

Renders .codebuddy/rules/*.mdc, skills links/copies, agents cards.
Disabled by default until explicitly enabled in targets.json.
"""

from .base import Adapter


class CodeBuddyAdapter(Adapter):
    kind = "codebuddy"
    capabilities = {"rules", "skills", "agents"}
