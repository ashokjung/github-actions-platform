package com.example.campaign;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

class CampaignControllerTest {

    private final CampaignController controller = new CampaignController(new CampaignService());

    @Test
    void createListAndGet() {
        Campaign created = controller.create(new CampaignController.CreateCampaign("Launch", 100));
        assertThat(controller.list()).containsExactly(created);
        assertThat(controller.get(created.id()).getBody()).isEqualTo(created);
        assertThat(controller.get(999).getStatusCode()).isEqualTo(HttpStatus.NOT_FOUND);
        assertThat(controller.badRequest(new IllegalArgumentException("bad"))).isEqualTo("bad");
    }
}
