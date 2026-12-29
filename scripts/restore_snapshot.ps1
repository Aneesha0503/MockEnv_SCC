<#
.SYNOPSIS
    Restore the pre-populated SCC v4 mock enterprise snapshot (PostgreSQL DB + documents).
.DESCRIPTION
    Loads seed/scc_v4_mock.dump into the running Docker Postgres container (scc_v4_mock),
    creates/updates the non-superuser NOBYPASSRLS read-only role `scc_app` with password from
    .env (V4_APP_DB_PASSWORD), extracts seed/storage_v4.tar.gz into ./storage/, and restarts
    the backend container.
#>

$ErrorActionPreference = "Stop"

# Read .env values if present
$envMap = @{}
if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        if ($_ -match '^([A-Z0-9_]+)=(.*)$') {
            $envMap[$matches[1]] = $matches[2].Trim()
        }
    }
}

$dbUser = if ($envMap.ContainsKey("MOCK_DB_USER")) { $envMap["MOCK_DB_USER"] } else { "scc_mock" }
$dbName = if ($envMap.ContainsKey("V4_DB_NAME")) { $envMap["V4_DB_NAME"] } else { "scc_v4_mock" }
$appPw  = if ($envMap.ContainsKey("V4_APP_DB_PASSWORD")) { $envMap["V4_APP_DB_PASSWORD"] } else { "scc_app_local_readonly" }

if (-not (Test-Path "seed/scc_v4_mock.dump")) {
    throw "Missing seed/scc_v4_mock.dump"
}
if (-not (Test-Path "seed/storage_v4.tar.gz")) {
    throw "Missing seed/storage_v4.tar.gz"
}

Write-Host "1/4 Extracting document storage snapshot to ./storage/ ..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path "storage" | Out-Null
if (Test-Path "storage/v4") {
    Remove-Item -Recurse -Force "storage/v4"
}
tar -xzf "seed/storage_v4.tar.gz" -C "storage"

Write-Host "2/4 Restoring PostgreSQL snapshot into $dbName ..." -ForegroundColor Cyan
docker cp "seed/scc_v4_mock.dump" "mockenv-db-1:/tmp/scc_v4_mock.dump"
docker exec mockenv-db-1 psql -U $dbUser -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$dbName' AND pid <> pg_backend_pid();" | Out-Null
docker exec mockenv-db-1 psql -U $dbUser -d postgres -c "DROP DATABASE IF EXISTS $dbName;" -c "CREATE DATABASE $dbName;"
docker exec mockenv-db-1 pg_restore -U $dbUser -d $dbName --no-owner --no-acl /tmp/scc_v4_mock.dump
docker exec mockenv-db-1 rm -f /tmp/scc_v4_mock.dump

Write-Host "3/4 Configuring read-only NOBYPASSRLS role scc_app ..." -ForegroundColor Cyan
$escapedPw = $appPw.Replace("'", "''")
$roleSql = @"
DO `$`$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'scc_app') THEN
        CREATE ROLE scc_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    ELSE
        ALTER ROLE scc_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
END
`$`$;
ALTER ROLE scc_app WITH PASSWORD '$escapedPw';
GRANT CONNECT ON DATABASE "$dbName" TO scc_app;
GRANT USAGE ON SCHEMA platform, organisation, commercial, supplier, document, contract, procurement, quality, maintenance, finance, trade, risk, communication, public TO scc_app;
GRANT SELECT ON ALL TABLES IN SCHEMA platform, organisation, commercial, supplier, document, contract, procurement, quality, maintenance, finance, trade, risk, communication TO scc_app;
GRANT SELECT ON public.v4_simulation_state TO scc_app;
GRANT EXECUTE ON FUNCTION public.app_current_tenant_id() TO scc_app;
"@
$roleSql | docker exec -i mockenv-db-1 psql -U $dbUser -d $dbName | Out-Null

Write-Host "4/4 Restarting backend container ..." -ForegroundColor Cyan
docker compose restart backend | Out-Null

Write-Host "Done! scc_v4_mock and ./storage/v4/ are ready." -ForegroundColor Green
Write-Host "  Health:    http://127.0.0.1:8080/healthz"
Write-Host "  OpenAPI:   http://127.0.0.1:8080/docs"
Write-Host "  ERD:       http://127.0.0.1:5173/v4-erd.html"
Write-Host "  SourceAPI: http://127.0.0.1:8080/api/v1/v4/source/suppliers (Bearer SOURCE_API_KEY)"
