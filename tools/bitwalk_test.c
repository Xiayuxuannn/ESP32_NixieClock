// Reference bit-walk test for the 8-tube A-plan (two 4-tube boards, 96-bit chain).
// GPIOs match the existing firmware: DO=GPIO6, CLK=GPIO7, LOCK=GPIO8.
// This file is NOT part of the ESP-IDF build; paste it into main/ or adapt it.
//
// What it does:
//   for bit = 0..95: shift a frame with exactly one bit set, latch once, wait 1s.
// Record which tube/cathode lights for each send bit, then fill the mapping table
// in docs/mapping-template.json.
//
// Safety: 170V must be on for the tubes to light. Keep the HV wiring covered and
// discharge the HV capacitors before touching the board.

#include "driver/gpio.h"
#include "esp_rom_sys.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#define DO_GPIO   GPIO_NUM_6
#define CLK_GPIO  GPIO_NUM_7
#define LOCK_GPIO GPIO_NUM_8   // the firmware's "OE_GPIO" is actually the 595 latch on this board

static const char *TAG = "BITWALK";

static void shift96(const uint8_t frame[12])
{
    for (int bit = 0; bit < 96; bit++) {
        gpio_set_level(DO_GPIO, (frame[bit / 8] >> (bit % 8)) & 1);
        gpio_set_level(CLK_GPIO, 0);
        esp_rom_delay_us(1);
        gpio_set_level(CLK_GPIO, 1);
        esp_rom_delay_us(1);
    }
    // Latch once after all 96 bits.
    gpio_set_level(LOCK_GPIO, 0);
    esp_rom_delay_us(1);
    gpio_set_level(LOCK_GPIO, 1);
    esp_rom_delay_us(1);
    gpio_set_level(LOCK_GPIO, 0);
}

void bitwalk_test(void)
{
    gpio_config_t io = {
        .pin_bit_mask = (1ULL << DO_GPIO) | (1ULL << CLK_GPIO) | (1ULL << LOCK_GPIO),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&io);
    gpio_set_level(LOCK_GPIO, 0);

    for (int bit = 0; bit < 96; bit++) {
        uint8_t frame[12] = {0};
        frame[bit / 8] = (uint8_t)(1u << (bit % 8));
        shift96(frame);
        ESP_LOGI(TAG, "send bit %d", bit);
        vTaskDelay(pdMS_TO_TICKS(1000));
    }

    uint8_t zero[12] = {0};
    shift96(zero);
    ESP_LOGI(TAG, "done; all off");
}
