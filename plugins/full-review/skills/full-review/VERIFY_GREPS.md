## S6: VERIFICATION COMMANDS

```yaml
# Run these to verify common issues. All MUST return 0 matches for PASS.

atlas_checks:
  - grep -rn '"""' {files}                           # docstrings (ACE #1)
  - grep -rn "# " {files} | grep -v "# AX:\|# type:\|# noqa"  # comments (ACE #1)
  - grep -rn "from atlas.*_shard_" {files}            # direct shard import (ACE #7)
  - grep -rn "time\.sleep\|requests\.\|open(" {files} # blocking in async (ACE #8)
  - grep -rn "\.dict()\|\.json()" {files}             # pydantic v1 (ACE #9)
  - grep -rn "TODO\|FIXME\|XXX" {files}               # forbidden (ACE #11)
  - grep -rn "model.*=.*['\"]gpt\|gemini\|claude" {files}  # hardcoded model (ACE #12)
  - grep -rn "\.wait(timeout=\|max_tokens\|cli_timeout" {files}  # hard limits (ACE #12b)

python_checks:
  - grep -rn "except:$\|except BaseException:" {files}  # bare except
  - grep -rn "not .*Column\|not .*\.c\." {files}        # SQLAlchemy not
  - grep -rn "setattr(" {files} | grep -v "_safe"       # unsafe setattr
  - grep -rn "f['\"].*SELECT\|f['\"].*INSERT\|f['\"].*UPDATE\|f['\"].*DELETE" {files}  # SQL injection

hive_checks:
  - grep -rn "except.*pass$" {files}                   # silent except pass (SIL-005)
  - grep -rn "import requests$" {files}                 # sync HTTP in async codebase
  - grep -rn "return True" {files} | grep -i "except"   # fail-open safety gates (SIL-003)
  - grep -rn 'return.*"ok".*True' {files} | grep -i "except"  # webhook returns OK on failure (SIL-002)
  - grep -rn "\\[:500\\]\\|\\[:200\\]\\|\\[:100\\]" {files}         # data truncation (LIM-001)
  - grep -rn "max_tokens=" {files} | grep -v "def \|#"  # recall max_tokens override (LIM-002)
  - grep -rn "_MAX_\|_LIMIT\|_THRESHOLD\|_CAP" {files}  # hardcoded limits to audit
  - grep -rEn "def [a-z_]+\([^)]*max_[a-z_]+[: ]*int *= *[0-9]+" {files}  # HARDLIMIT-001: hardcoded cap in function signature default
  - grep -rEn "limit *= *[0-9]+|max_pages *= *[0-9]+|max_results *= *[0-9]+|top_n *= *[0-9]+" {files}  # HARDLIMIT-001: any function-level cap with magic number
  - grep -rn "LANG_IDS\s*=\s*\[\|LANGUAGES\s*=\s*\[\|languages\s*=\s*\[\"" {files}  # HARDLIMIT-002: hardcoded language list (should query sales channel)
  - grep -rn "os.environ.get.*,.*\"[0-9]" {files}       # env var with hardcoded numeric default (CFG-005)
  - grep -rn "= {\".*act_\|= \"act_\|= \"[0-9a-f]\{32\}\"" {files}  # hardcoded account/UUID (ARC-003)
  - grep -rn "timedelta(days=[0-9]" {files}             # hardcoded time periods (CFG-001)

config_propagation_checks:
  - python3 -c "from pathlib import Path; import yaml; root=Path('{repo_root}') / 'projects'; paths=sorted(root.glob('*/config.yaml')) if root.exists() else []; [print(str(p)) or [print(k) for k in ((yaml.safe_load(p.read_text()) or {}).get('brain', {}))] for p in paths]"  # config fields to trace across project configs
  - grep -rn "config\.\|_config\." {files} | grep -v "test_\|#"  # config reads — cross-ref with config.py fields
  - grep -rn '^\$\{' {repo_root}/projects/*/config.yaml  # unexpanded env vars in YAML (CFG-004)

integration_completeness_checks:  # UNWIRED-001, UNWIRED-002
  # For every new def/class in the diff, verify it has at least one call site
  - |
    for symbol in $(git diff --unified=0 -- '*.py' | grep "^+.*\\(def\\|class\\) " | sed -E 's/.*(def|class) ([a-zA-Z_][a-zA-Z0-9_]*).*/\\2/' | grep -v "^_\\|^test_"); do
      count=$(grep -r --include="*.py" "$symbol" {repo_root} | grep -v "def $symbol\\|class $symbol\\|^#\\|test_" | wc -l)
      if [ "$count" -lt 1 ]; then echo "UNWIRED: $symbol defined but 0 call sites"; fi
    done
  # Check that base.py identity keys appear downstream (not overridden by domain specs)
  - |
    if git diff HEAD~1 -- '*.py' | grep -q "I_AM\|DNA\|ROUTING"; then
      echo "Base identity changed — checking domain spec compatibility:"
      grep -rn '"ROLE"' {repo_root}/hive/domains/*/prompts.py && echo "WARNING: domain specs still use ROLE (should use SESSION after identity v2)"
      grep -rn '"authority".*"founder_clone"' {repo_root}/hive/domains/*/prompts.py && echo "WARNING: domain specs override identity with founder_clone"
    fi

ace_v16_extended:  # mandates 13-15
  - grep -rn "You are a\|you are an\|As a helpful" {files}  # prose prompts (ACE #13 M2M_PROMPTS)
  - grep -rn "password=\|api_key=\|secret=" {files}          # hardcoded secrets (ACE #15)
  - grep -rn "ANTHROPIC_API_KEY\|OPENAI_API_KEY" {files} | grep -v "os.environ\|getenv\|\.env"  # key not from env

api_key_in_url_checks:  # keys in URLs leak via logs, errors, browser output
  - grep -rn '?key={' {files}                                 # API key as URL query param (SEC-KEY-URL)
  - grep -rn '?key=%s\|?key=" +\|?key=" \.' {files}          # API key via sprintf/concat
  - grep -rn '?apikey={\|?apikey=%s' {files}                  # apikey variant
  - grep -rn '?access_token={\|?access_token=%s' {files}      # OAuth token in URL
  - grep -rn '?secret={\|?secret=%s' {files}                  # secret in URL
  - grep -rn '?token={\|?token=%s' {files}                    # generic token in URL
  # Accepted exceptions: PageSpeed API (Google requires key in URL), Bing WMT (no header auth)
  # Fix: move to HTTP header (x-goog-api-key, Authorization: Bearer, X-Custom-Header)
```

