# Byterex APIの開発

- Pythonプロジェクトの設定と依存は `api/pyproject.toml` で管理する。
- `src/byterex/main.py` はFastAPIの組み立てとlifespan、`settings.py` は設定、`models.py` は共有する状態の型を担当する。
- `api/` はHTTPの受付と応答、`control/` は接続と状態更新の管理、`drivers/` は機器固有の通信を担当する。移動処理を追加する際の制限は `control/limits.py` に置く。
- 機器の接続・通信・解放はコントローラーが所有する一つのワーカーに集める。HTTPは公開済みのスナップショットを参照する。
- リポジトリルートで `python -m pip install -e "./api[dev]"` と `python -m pytest api/tests` を実行する。テスト用ドライバーはテストでコントローラーに注入する。
