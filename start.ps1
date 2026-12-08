# Inicia o GeneraAnalyser localmente (http://127.0.0.1:8000)
# 1ª vez: baixa referências públicas, processa os genomas e compila o frontend.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path "data\refs\clinvar_GRCh37.vcf.gz")) { py backend\download_refs.py }
# Reprocessa se o banco não existe ou se algum CSV em gen\ (father, mother, me) ou painel em panels\ é mais novo que ele
# (ex.: você acabou de adicionar gen\mother.csv ou editou panels\caracteristicas.yaml).
$csvs = @(Get-ChildItem "gen\father.csv", "gen\mother.csv", "gen\me.csv", "panels\*.yaml" -ErrorAction SilentlyContinue)
$stale = -not (Test-Path "data\genome.db") -or
         ($csvs | Where-Object { $_.LastWriteTime -gt (Get-Item "data\genome.db").LastWriteTime })
if ($stale) { py backend\process_genome.py }
if (-not (Test-Path "frontend\dist\index.html")) { Push-Location frontend; npm install; npm run build; Pop-Location }
Start-Process "http://127.0.0.1:8000"
py -m uvicorn server:app --app-dir backend --host 127.0.0.1 --port 8000
