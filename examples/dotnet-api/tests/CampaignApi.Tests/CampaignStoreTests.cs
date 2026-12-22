namespace CampaignApi.Tests;

public class CampaignStoreTests
{
    [Fact]
    public void CreateAndFind()
    {
        var store = new CampaignStore();
        var created = store.Create(new CreateCampaign("  Spring ", 100m));

        Assert.Equal("Spring", created.Name);
        Assert.Equal(created, store.Find(created.Id));
        Assert.Single(store.All());
    }

    [Theory]
    [InlineData("", 1)]
    [InlineData("x", -1)]
    public void RejectsInvalidInput(string name, decimal budget)
    {
        var store = new CampaignStore();
        Assert.Throws<ArgumentException>(() => store.Create(new CreateCampaign(name, budget)));
    }

    [Fact]
    public void UnknownIdReturnsNull() => Assert.Null(new CampaignStore().Find(42));
}
