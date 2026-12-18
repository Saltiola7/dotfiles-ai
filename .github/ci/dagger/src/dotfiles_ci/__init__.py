"""Native CI checks for the Dotfiles AI repository.

Dagger owns test execution and the check definitions here; a workflow file
triggers or reports. Every check runs against a staged snapshot of a committed
tree, never against a developer's working copy.
"""

from .main import DotfilesCi as DotfilesCi
