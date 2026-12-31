# Load on the compute node, including from non-login job scripts.
_epic_workspace="/workspace/users/$(id -un)"
if [ -d "$_epic_workspace" ] && [ -w "$_epic_workspace" ] && [ -x "$_epic_workspace" ]; then
    export EPIC_WORKSPACE="$_epic_workspace"
    export PIP_CACHE_DIR="$EPIC_WORKSPACE/.cache/pip"
    export CONDA_ENVS_PATH="$EPIC_WORKSPACE/envs"
    export CONDA_PKGS_DIRS="/workspace/shared/conda/pkgs:$EPIC_WORKSPACE/.cache/conda/pkgs"
fi
unset _epic_workspace
