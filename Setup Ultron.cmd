@echo off
rem One-time setup for a Windows 10/11 laptop: installs uv and Node.js if missing, then the README quick-start deps.
cd /d "%~dp0"
where uv >nul 2>&1 || winget install -e --id astral-sh.uv --accept-source-agreements --accept-package-agreements || goto :fail
where node >nul 2>&1 || winget install -e --id OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements || goto :fail
where ffmpeg >nul 2>&1 || winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements || goto :fail
rem winget updates PATH only for new windows, so add the default install folders for this run.
set "PATH=%PATH%;%USERPROFILE%\.local\bin;%LOCALAPPDATA%\Microsoft\WinGet\Links;%ProgramFiles%\nodejs"
uv sync --extra desktop --extra voice --extra ultron-desktop --extra browser --extra openhands || goto :fail
rem OpenHands needs Python 3.12+; on 3.11 uv skips it quietly, so say so.
uv run python -c "import openhands.sdk" >nul 2>&1 || echo OpenHands coding agent not installed: it needs Python 3.12 or newer. See LAPTOP.md section 10.
pushd frontend
call npm install || (popd & goto :fail)
popd
rem Trading (StoMar) is its own Python project in trading\.
pushd trading
uv sync || (popd & goto :fail)
popd
rem Backtesting (VectorBT) is its own Python project in quant\.
pushd quant
uv sync || (popd & goto :fail)
popd
rem Trading skills: add the skill repos to Ultron's config once, then import them.
set "OJ=%USERPROFILE%\.openjarvis"
if not exist "%OJ%" mkdir "%OJ%"
findstr /c:"claude-trading-skills" "%OJ%\config.toml" >nul 2>&1 || type "configs\trading-skills.toml" >> "%OJ%\config.toml"
findstr /c:"blender-ai-plugin" "%OJ%\config.toml" >nul 2>&1 || type "configs\blender-skills.toml" >> "%OJ%\config.toml"
findstr /c:"EL4CTEO/blender-skills" "%OJ%\config.toml" >nul 2>&1 || type "configs\blender-skills-2.toml" >> "%OJ%\config.toml"
findstr /c:"obra/superpowers" "%OJ%\config.toml" >nul 2>&1 || type "configs\agent-skills.toml" >> "%OJ%\config.toml"
findstr /c:"knowledge-work-plugins" "%OJ%\config.toml" >nul 2>&1 || type "configs\startup-skills.toml" >> "%OJ%\config.toml"
rem MCP servers (Blender, Composio, n8n) go in mcp-servers.json; Ultron reads it when config.toml names none.
uv run python configs\merge_mcp.py || echo Could not add MCP servers. Run "uv run python configs\merge_mcp.py" later.
uv run ultron skill sync || echo Skill import failed. Run "uv run ultron skill sync" later.
echo.
echo Setup done. Next steps are in LAPTOP.md (API key, Telegram, skills, trading, video, Blender).
echo Then double-click "Start Ultron.cmd".
pause
exit /b 0
:fail
echo.
echo Setup failed. Read the error above. If winget is missing, install uv and Node.js 22+ by hand, then run this again.
pause
exit /b 1
