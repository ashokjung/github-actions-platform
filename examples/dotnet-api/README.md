# Example: ASP.NET Core minimal API (.NET 10)

Consumer example for `dotnet-ci.yml`: solution with an API project and an
xUnit test project (Coverlet collector for coverage, WebApplicationFactory for
in-memory API tests). `Directory.Build.props` and `.editorconfig` are copied
from `configs/dotnet/`.

```bash
dotnet restore && dotnet build -c Release
dotnet format --verify-no-changes
dotnet test -c Release --collect "XPlat Code Coverage"
```
