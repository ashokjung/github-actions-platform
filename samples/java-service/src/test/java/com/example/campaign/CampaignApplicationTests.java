package com.example.campaign;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CampaignApplicationTests {

    @Autowired
    private CampaignController controller;

    @Test
    void contextLoads() {
        assertThat(controller).isNotNull();
    }
}
