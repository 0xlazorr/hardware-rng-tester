/* Host stub test harness for firmware/adc_rng.c */
#include "adc_rng.h"
#include <stdio.h>
#include <string.h>

static uint16_t mock_samples[512];
static size_t mock_len = 0;
static size_t mock_pos = 0;
static uint16_t mock_default = 0u;

static uint8_t uart_out[64];
static size_t uart_count = 0;
static uint32_t delay_calls = 0;
static uint32_t last_delay_us = 0;

static void reset_hal(const uint16_t *samples, size_t len, uint16_t fallback) {
    if (samples && len > 0) {
        memcpy(mock_samples, samples, len * sizeof(uint16_t));
    }
    mock_len = len;
    mock_pos = 0;
    mock_default = fallback;
    uart_count = 0;
    delay_calls = 0;
    last_delay_us = 0;
}

uint16_t hal_adc_read_raw(void) {
    if (mock_pos < mock_len) {
        return mock_samples[mock_pos++];
    }
    return mock_default;
}

void hal_delay_us(uint32_t us) {
    delay_calls++;
    last_delay_us = us;
}

void hal_uart_write_byte(uint8_t b) {
    if (uart_count < sizeof(uart_out)) {
        uart_out[uart_count++] = b;
    }
}

int main(void) {
    /* 1. Healthy ADC LSB packing: 0xA5 (10100101), 0x3C (00111100) */
    const uint16_t healthy[16] = {
        0x0101u, 0x0100u, 0x0201u, 0x0200u, 0x0300u, 0x0301u, 0x0400u, 0x0401u,
        0x0500u, 0x0500u, 0x0601u, 0x0601u, 0x0701u, 0x0701u, 0x0800u, 0x0800u
    };
    reset_hal(healthy, 16, 0u);
    if (stream_adc_lsb_bytes(2u, 25u) != 0) {
        fprintf(stderr, "FAIL: healthy capture returned error\n");
        return 1;
    }
    if (uart_count != 2 || uart_out[0] != 0xA5u || uart_out[1] != 0x3Cu) {
        fprintf(stderr, "FAIL: unexpected packed bytes (got %zu: 0x%02x 0x%02x)\n",
                uart_count, uart_out[0], uart_out[1]);
        return 1;
    }
    if (delay_calls != 16u || last_delay_us != 25u) {
        fprintf(stderr, "FAIL: unexpected delay count %u\n", delay_calls);
        return 1;
    }

    /* 2. Stuck-at-0 ADC must trip continuous health check and return -1 */
    reset_hal(NULL, 0, 0x0000u);
    if (stream_adc_lsb_bytes(16u, 0u) != -1) {
        fprintf(stderr, "FAIL: stuck-at-0 ADC was not rejected\n");
        return 1;
    }

    /* 3. Stuck-at-1 ADC must trip continuous health check and return -1 */
    reset_hal(NULL, 0, 0x0FFFu);
    if (stream_adc_lsb_bytes(16u, 0u) != -1) {
        fprintf(stderr, "FAIL: stuck-at-1 ADC was not rejected\n");
        return 1;
    }

    /* 4. Zero-byte request succeeds cleanly */
    reset_hal(NULL, 0, 0x0000u);
    if (stream_adc_lsb_bytes(0u, 10u) != 0 || uart_count != 0 || delay_calls != 0) {
        fprintf(stderr, "FAIL: zero-byte capture failed\n");
        return 1;
    }

    printf("OK: adc_rng host stub tests passed\n");
    return 0;
}
