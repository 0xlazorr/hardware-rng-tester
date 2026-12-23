/* Microcontroller ADC LSB entropy collector packing 8 raw samples per UART byte */
#include <stdint.h>

extern uint16_t hal_adc_read_raw(void);
extern void hal_delay_us(uint32_t us);
extern void hal_uart_write_byte(uint8_t b);

/* Wait sample_delay_us between consecutive ADC conversions to reduce sample correlation. */
void stream_adc_lsb_bytes(uint32_t num_bytes, uint32_t sample_delay_us) {
    for (uint32_t n = 0; n < num_bytes; n++) {
        uint8_t packed = 0;
        for (int bit = 7; bit >= 0; bit--) {
            uint16_t sample = hal_adc_read_raw();
            packed = (uint8_t)((packed << 1) | (sample & 1u));
            if (sample_delay_us > 0) {
                hal_delay_us(sample_delay_us);
            }
        }
        hal_uart_write_byte(packed);
    }
}
