/* Microcontroller ADC LSB entropy collector packing 8 raw samples per UART byte with stuck-ADC detection */
#include "adc_rng.h"

int stream_adc_lsb_bytes(uint32_t num_bytes, uint32_t sample_delay_us) {
    uint32_t same_bit_run = 0u;
    uint8_t last_bit = 0u;
    int has_last = 0;

    for (uint32_t n = 0u; n < num_bytes; n++) {
        uint8_t packed = 0u;
        for (int bit_idx = 0; bit_idx < 8; bit_idx++) {
            uint16_t sample = hal_adc_read_raw();
            uint8_t lsb = (uint8_t)(sample & 1u);

            if (has_last && lsb == last_bit) {
                same_bit_run++;
                if (same_bit_run >= ADC_RNG_STUCK_BIT_LIMIT) {
                    return -1;
                }
            } else {
                last_bit = lsb;
                same_bit_run = 1u;
                has_last = 1;
            }

            packed = (uint8_t)(((uint32_t)packed << 1u) | (uint32_t)lsb);
            if (sample_delay_us > 0u) {
                hal_delay_us(sample_delay_us);
            }
        }
        hal_uart_write_byte(packed);
    }
    return 0;
}
