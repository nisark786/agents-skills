# Technology radar — 2026-12-14

This is an engineering recommendation, not a claim that each package's newest release was verified. Verify stable support, compatibility, security advisories and cost at adoption.

| Status | Technology | Adoption condition |
|---|---|---|
| Adopt | Strict TypeScript, React server/client boundaries, WCAG 2.2 | Compatible application and measurable UX goals |
| Adopt | uv, Pydantic v2, supported PostgreSQL, PyMongo Async | Locked versions and migration tests |
| Adopt | OpenTelemetry, SBOM, OIDC CI credentials | Privacy and supply-chain requirements |
| Evaluate | React Compiler, Next Cache Components | Benchmark and test framework/version compatibility |
| Evaluate | Temporal, NATS JetStream, Valkey | Durable execution, messaging or caching requirements justify operational cost |
| Evaluate | DuckDB, Polars, Arrow | Analytical/data-transformation workloads; benchmark against PostgreSQL/Python baseline |
| Evaluate | OpenFGA, Cedar | Relationship/attribute policy complexity justifies external decision layer |
| Evaluate | PgBouncer | Connection saturation and transaction-pooling compatibility |
| Evaluate | Web Workers, WASM, native code | Profiled CPU bottleneck and portability constraints |
| Default | [Turbopack](https://nextjs.org/docs/app/guides/upgrading/version-16) on Next.js 16 | Verify custom webpack loaders and production output before switching existing builds |
| Maintain | [ARQ](https://github.com/python-arq/arq) | Existing deployments only. Assess recovery and migration costs |
| Watch | Free-threaded Python, local-first, WebTransport | Extension/browser support, maturity and measured benefit |

Sources: [Next.js production](https://nextjs.org/docs/app/guides/production-checklist), [React](https://react.dev/), [Python free threading](https://docs.python.org/3/howto/free-threading-python.html), [uv](https://docs.astral.sh/uv/), [MongoDB migration](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/), [Temporal](https://docs.temporal.io/), [OpenTelemetry](https://opentelemetry.io/docs/), [DuckDB](https://duckdb.org/docs/), [Polars](https://docs.pola.rs/), [OpenFGA](https://openfga.dev/docs/).
