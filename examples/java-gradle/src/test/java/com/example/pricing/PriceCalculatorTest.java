package com.example.pricing;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class PriceCalculatorTest {

    @Test
    void appliesDiscountThenVat() {
        assertEquals(new BigDecimal("108.00"), PriceCalculator.gross(new BigDecimal("100"), 10, 20));
    }

    @Test
    void rejectsInvalidArguments() {
        assertThrows(IllegalArgumentException.class, () -> PriceCalculator.gross(new BigDecimal("-1"), 0, 0));
        assertThrows(IllegalArgumentException.class, () -> PriceCalculator.gross(BigDecimal.ONE, 101, 0));
    }
}
