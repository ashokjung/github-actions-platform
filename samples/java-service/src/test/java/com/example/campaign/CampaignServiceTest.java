package com.example.campaign;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class CampaignServiceTest {

    private final CampaignService service = new CampaignService();

    @Test
    void createsAndFindsCampaigns() {
        Campaign created = service.create("  Spring sale ", 1500);
        assertThat(created.name()).isEqualTo("Spring sale");
        assertThat(service.find(created.id())).contains(created);
        assertThat(service.findAll()).hasSize(1);
        assertThat(service.totalBudget()).isEqualTo(1500);
    }

    @Test
    void rejectsInvalidInput() {
        assertThatThrownBy(() -> service.create(" ", 10)).isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> service.create("x", -1)).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void unknownIdIsEmpty() {
        assertThat(service.find(42)).isEmpty();
    }
}
