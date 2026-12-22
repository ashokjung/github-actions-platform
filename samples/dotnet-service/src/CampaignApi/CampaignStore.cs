using System.Collections.Concurrent;

namespace CampaignApi;

public sealed record Campaign(int Id, string Name, decimal Budget);

public sealed record CreateCampaign(string Name, decimal Budget);

public sealed class CampaignStore
{
    private readonly ConcurrentDictionary<int, Campaign> _campaigns = new();
    private int _sequence;

    public Campaign Create(CreateCampaign request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (string.IsNullOrWhiteSpace(request.Name))
        {
            throw new ArgumentException("Name must not be empty.", nameof(request));
        }

        if (request.Budget < 0)
        {
            throw new ArgumentException("Budget must not be negative.", nameof(request));
        }

        var campaign = new Campaign(Interlocked.Increment(ref _sequence), request.Name.Trim(), request.Budget);
        _campaigns[campaign.Id] = campaign;
        return campaign;
    }

    public Campaign? Find(int id) => _campaigns.TryGetValue(id, out var campaign) ? campaign : null;

    public IReadOnlyCollection<Campaign> All() => _campaigns.Values.OrderBy(c => c.Id).ToArray();
}
