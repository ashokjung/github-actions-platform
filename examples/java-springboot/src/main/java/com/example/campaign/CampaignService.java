package com.example.campaign;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.stereotype.Service;

/** In-memory campaign store; replace with a repository in a real service. */
@Service
public class CampaignService {

    private final Map<Long, Campaign> campaigns = new ConcurrentHashMap<>();
    private final AtomicLong sequence = new AtomicLong();

    public Campaign create(String name, double budget) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        if (budget < 0) {
            throw new IllegalArgumentException("budget must not be negative");
        }
        Campaign campaign = new Campaign(sequence.incrementAndGet(), name.trim(), budget);
        campaigns.put(campaign.id(), campaign);
        return campaign;
    }

    public Optional<Campaign> find(long id) {
        return Optional.ofNullable(campaigns.get(id));
    }

    public List<Campaign> findAll() {
        return new ArrayList<>(campaigns.values());
    }

    public double totalBudget() {
        return campaigns.values().stream().mapToDouble(Campaign::budget).sum();
    }
}
