using System.Net;
using System.Net.Http.Json;
using Microsoft.AspNetCore.Mvc.Testing;

namespace CampaignApi.Tests;

public class ApiTests(WebApplicationFactory<Program> factory) : IClassFixture<WebApplicationFactory<Program>>
{
    [Fact]
    public async Task HealthIsOk()
    {
        var client = factory.CreateClient();
        var response = await client.GetAsync(new Uri("/health", UriKind.Relative));
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
    }

    [Fact]
    public async Task CreateThenGet()
    {
        var client = factory.CreateClient();
        var created = await client.PostAsJsonAsync(new Uri("/api/campaigns", UriKind.Relative), new { name = "Launch", budget = 10 });
        Assert.Equal(HttpStatusCode.Created, created.StatusCode);

        var bad = await client.PostAsJsonAsync(new Uri("/api/campaigns", UriKind.Relative), new { name = "", budget = 10 });
        Assert.Equal(HttpStatusCode.BadRequest, bad.StatusCode);

        var missing = await client.GetAsync(new Uri("/api/campaigns/999", UriKind.Relative));
        Assert.Equal(HttpStatusCode.NotFound, missing.StatusCode);
    }
}
