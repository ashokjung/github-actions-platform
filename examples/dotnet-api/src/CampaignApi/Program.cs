using CampaignApi;

var builder = WebApplication.CreateBuilder(args);
builder.Services.AddSingleton<CampaignStore>();

var app = builder.Build();

app.MapGet("/health", () => Results.Ok(new { status = "ok" }));
app.MapGet("/api/campaigns", (CampaignStore store) => store.All());
app.MapGet("/api/campaigns/{id:int}", (int id, CampaignStore store) =>
    store.Find(id) is { } campaign ? Results.Ok(campaign) : Results.NotFound());
app.MapPost("/api/campaigns", (CreateCampaign request, CampaignStore store) =>
{
    try
    {
        var campaign = store.Create(request);
        return Results.Created($"/api/campaigns/{campaign.Id}", campaign);
    }
    catch (ArgumentException ex)
    {
        return Results.BadRequest(new { error = ex.Message });
    }
});

app.Run();

/// <summary>Entry point marker used by WebApplicationFactory in tests.</summary>
public partial class Program;
