package com.example.pricing;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** Applies a percentage discount and VAT to a net price. */
public final class PriceCalculator {

    private PriceCalculator() {
    }

    public static BigDecimal gross(BigDecimal net, int discountPercent, int vatPercent) {
        if (net.signum() < 0) {
            throw new IllegalArgumentException("net must not be negative");
        }
        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException("discount must be 0..100");
        }
        BigDecimal discounted = net.multiply(BigDecimal.valueOf(100 - discountPercent)).divide(BigDecimal.valueOf(100));
        BigDecimal withVat = discounted.multiply(BigDecimal.valueOf(100 + vatPercent)).divide(BigDecimal.valueOf(100));
        return withVat.setScale(2, RoundingMode.HALF_UP);
    }
}
