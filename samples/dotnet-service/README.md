# dotnet-service — ASP.NET Core (.NET 10) on github-actions-platform

A minimal campaign API with an xUnit test project. The pipeline restores,
builds with Roslyn analyzers, checks formatting, runs tests with Coverlet
coverage, publishes the app, builds and scans an image and creates releases.

## Files that matter

```text
.github/workflows/pipeline.yml          CI -> image -> release
.github/workflows/security-nightly.yml  daily full scan (CodeQL csharp on public repos)
global.json                             SDK version used locally AND in CI
Directory.Build.props, .editorconfig    analyzers (latest-recommended), code style, deterministic builds
CampaignApi.sln                         solution passed as `project:`
tests/CampaignApi.Tests/                xUnit + coverlet.collector + WebApplicationFactory
```

## Use it

1. Copy into a new repository; replace `your-github-username` in `.github/workflows/*.yml`.
   Add repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN`
   ([setup](../../docs/docker-hub.md)).
2. Open a pull request. Expected jobs:

   | Job | What you see |
   |---|---|
   | `ci / Build, test & publish` | build (analyzer warnings shown), `dotnet format` check, TRX test table, Coverlet coverage vs 70% |
   | `ci / Security / …` | Gitleaks, Semgrep (`p/csharp`), Trivy (NuGet + Dockerfile), CodeQL `csharp` (public repo) |
   | `image / …` | multi-stage Docker build, Trivy image scan, pushed to Docker Hub as `pr-<number>` |

3. Merge → image pushed to Docker Hub (`main`, `sha-…` tags); tag `v1.0.0` → release with the published app zipped
   (`dotnet-service-app.zip`) + checksums.

## Coverage requirement

Coverage comes from `coverlet.collector` in the test project — keep that
package, otherwise the gate reports *Coverage report missing* when
`coverage-threshold > 0`.

## Run the same checks locally

```bash
dotnet restore
dotnet build -c Release --no-restore
dotnet format --verify-no-changes
dotnet test -c Release --no-build --collect "XPlat Code Coverage" --logger trx --results-directory TestResults
```

## Tune it

| Want | Change in `pipeline.yml` (`ci` job) |
|---|---|
| Fail on analyzer warnings | `treat-warnings-as-errors: true` |
| Separate integration tests | `test-filter: Category!=Integration`, `run-integration-tests: true` (mark tests with `[Trait("Category","Integration")]`) |
| NuGet package for a library | `pack: true` (drop `publish-project`) |
| Private NuGet feed | `nuget-source-url:` + secrets `NUGET_USERNAME`, `NUGET_AUTH_TOKEN` |
| .NET 8/9 | change `global.json` and the `TargetFramework` in the `.csproj` files |

All inputs: [docs/reference.md](../../docs/reference.md#dotnet-ciyml--net-ci).
