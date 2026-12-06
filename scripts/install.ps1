# Link every <source>/<name> skill in this repo into a local agent's skill directory,
# so edits made here are picked up immediately without copying files around.
#
# Usage:
#   .\scripts\install.ps1                                   # links skills\ into ~/.claude/skills (Claude Code)
#   .\scripts\install.ps1 -Target "$HOME\.other-agent\skills"
#   .\scripts\install.ps1 -Copy                              # copy instead of junction
#   .\scripts\install.ps1 -Source <dir>                      # link the skills in <dir> instead of skills\
#                                                            # (relative to the repo root; takes a list)
#   .\scripts\install.ps1 -Prune                             # also remove stale links (see below)
#
# A link in the target that points into this repo but no longer leads to a skill -- the skill
# was renamed, moved or deleted -- is reported on every run and removed with -Prune. Links
# that point anywhere else are never touched.

param(
    [string]$Target = "$env:USERPROFILE\.claude\skills",
    [string[]]$Source = @("skills"),
    [switch]$Copy,
    [switch]$Prune
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

New-Item -ItemType Directory -Force -Path $Target | Out-Null

foreach ($src in $Source) {
    $sourceDir = if ([System.IO.Path]::IsPathRooted($src)) { $src } else { Join-Path $repoRoot $src }
    if (-not (Test-Path $sourceDir -PathType Container)) {
        throw "No such skill directory: $sourceDir"
    }

    Get-ChildItem -Path $sourceDir -Directory | ForEach-Object {
        $name = $_.Name
        $dest = Join-Path $Target $name

        if (-not (Test-Path (Join-Path $_.FullName "SKILL.md"))) {
            Write-Output "skip (no SKILL.md): $name"
            return
        }

        if (Test-Path $dest) {
            Write-Output "skip (exists): $name"
            return
        }

        if ($Copy) {
            Copy-Item -Recurse -Path $_.FullName -Destination $dest
            Write-Output "copied: $name"
        } else {
            # Junction: no admin/Developer-Mode requirement, unlike New-Item -ItemType SymbolicLink.
            New-Item -ItemType Junction -Path $dest -Target $_.FullName | Out-Null
            Write-Output "linked: $name -> $($_.FullName)"
        }
    }
}

# Stale links: point into this repo, but there is no skill at the other end any more.
$stale = $false
Get-ChildItem -Path $Target -Force | Where-Object { $_.LinkType } | ForEach-Object {
    $linkTarget = @($_.Target)[0]
    if (-not $linkTarget) { return }
    if (-not $linkTarget.StartsWith($repoRoot, [System.StringComparison]::OrdinalIgnoreCase)) { return }
    if (Test-Path (Join-Path $linkTarget "SKILL.md")) { return }

    if ($Prune) {
        # Delete() removes the junction itself, never the contents it points at.
        $_.Delete()
        Write-Output "pruned: $($_.Name) -> $linkTarget"
    } else {
        Write-Output "stale: $($_.Name) -> $linkTarget"
        $script:stale = $true
    }
}
if ($stale) {
    Write-Output "Stale links found (skills renamed, moved or removed). Re-run with -Prune to remove them."
}

Write-Output "Done. Skills available under: $Target"
