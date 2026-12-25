#ifndef ADC_RNG_H
#define ADC_RNG_H

#include <stdint.h>

#define ADC_RNG_STUCK_BIT_LIMIT 40u

extern uint16_t hal_adc_read_raw(void);
extern void hal_delay_us(uint32_t us);
extern void hal_uart_write_byte(uint8_t b);

/* Collect num_bytes packed LSBs; returns 0 on success, -1 if stuck-ADC health check trips. */
int stream_adc_lsb_bytes(uint32_t num_bytes, uint32_t sample_delay_us);

#endif
