CC ?= gcc
CFLAGS = -std=c11 -O2 -Wall -Wextra -Werror -Wpedantic -Wconversion

.PHONY: all test clean

all: test_adc_rng_host

test_adc_rng_host: firmware/adc_rng.c firmware/adc_rng.h firmware/test_adc_rng_host.c
	$(CC) $(CFLAGS) firmware/adc_rng.c firmware/test_adc_rng_host.c -o test_adc_rng_host

test: test_adc_rng_host
	./test_adc_rng_host

clean:
	rm -f test_adc_rng_host *.o
