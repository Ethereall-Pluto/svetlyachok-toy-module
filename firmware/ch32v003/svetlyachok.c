// «Світлячок» — тестовий модуль дерев'яної іграшки.
// MCU: CH32V003J4M6 (SOP-8), фреймворк ch32fun (https://github.com/cnlohr/ch32fun).
//
// Сценарій: дитина натискає кнопку -> 3 світлодіоди «світлячки» мерехтять
// під коротку мелодію (~3,7 с) -> модуль засинає у standby (~9 мкА за даташитом).
//
// Розпіновка SOP-8 (див. документацію, розділ «Схема»):
//   pin 1  PD6  -> LED3 (через резистор на GND). PA1 на цьому ж виводі лишається входом без підтяжки.
//   pin 2  VSS
//   pin 3  PA2  -> LED1
//   pin 4  VDD
//   pin 5  PC1  <- кнопка на GND (внутрішня підтяжка вгору, EXTI1 будить зі standby)
//   pin 6  PC2  -> LED2
//   pin 7  PC4  -> затвор 2N7002, пищалка (TIM1_CH4, апаратний ШІМ)
//   pin 8  PD1  SWIO — тільки прошивка. PD4/PD5 на цьому ж виводі не чіпаємо.

#include "ch32fun.h"

#define PIN_LED1   PA2
#define PIN_LED2   PC2
#define PIN_LED3   PD6
#define PIN_BTN    PC1
#define PIN_BUZ    PC4

#define BOOT_WINDOW_MS   3000  // вікно після подачі живлення, коли SWIO гарантовано доступний для прошивки
#define DEBOUNCE_MS      20
#define PWM_LEVELS       32    // градації яскравості LED (програмний ШІМ ~1 кГц)
#define BUZ_DUTY_DIV     4     // шпаруватість пищалки = 1/BUZ_DUTY_DIV; більше -> тихіше

typedef struct {
	uint16_t hz;   // 0 = пауза
	uint16_t ms;
} note_t;

// Оригінальний короткий мотив у зоні 1,3–2,6 кГц (ближче до резонансу малих п'єзо — гучніше при меншому струмі).
static const note_t melody[] = {
	{1319, 180}, {1568, 180}, {2093, 360},
	{1568, 180}, {1760, 180}, {2093, 360},
	{2637, 500}, {0, 120},    {2093, 600},
};
#define MELODY_LEN (sizeof(melody) / sizeof(melody[0]))

// ---------- LED ----------

static void leds_write(uint8_t a, uint8_t b, uint8_t c)
{
	funDigitalWrite(PIN_LED1, a);
	funDigitalWrite(PIN_LED2, b);
	funDigitalWrite(PIN_LED3, c);
}

// Один період програмного ШІМ (~1 мс): рівні 0..PWM_LEVELS-1.
static void leds_pwm_frame(uint8_t l1, uint8_t l2, uint8_t l3)
{
	for (uint8_t step = 0; step < PWM_LEVELS; step++) {
		leds_write(step < l1, step < l2, step < l3);
		Delay_Us(31);
	}
}

// ---------- Пищалка ----------

static void buzzer_tone(uint16_t hz)
{
	if (hz == 0) {
		TIM1->CH4CVR = 0;
		return;
	}
	// TIM1 тактується 1 МГц (див. buzzer_init), тож період = 1e6 / hz тиків.
	uint16_t period = (uint16_t)(1000000UL / hz);
	TIM1->ATRLR = period - 1;
	TIM1->CH4CVR = period / BUZ_DUTY_DIV;
	TIM1->SWEVGR = TIM_UG;
}

static void buzzer_init(void)
{
	RCC->APB2PCENR |= RCC_APB2Periph_TIM1;
	RCC->APB2PRSTR |= RCC_APB2Periph_TIM1;
	RCC->APB2PRSTR &= ~RCC_APB2Periph_TIM1;

	TIM1->PSC = (FUNCONF_SYSTEM_CORE_CLOCK / 1000000) - 1;  // 1 МГц
	TIM1->CHCTLR2 = TIM_OC4M_2 | TIM_OC4M_1 | TIM_OC4PE;      // PWM mode 1
	TIM1->CCER = TIM_CC4E;
	TIM1->CH4CVR = 0;
	TIM1->BDTR = TIM_MOE;
	TIM1->CTLR1 = TIM_ARPE | TIM_CEN;

	funPinMode(PIN_BUZ, GPIO_CFGLR_OUT_10Mhz_AF_PP);
}

static void buzzer_off(void)
{
	// Перед сном: таймер вимкнено, затвор MOSFET жорстко в 0 — пищалка без струму.
	TIM1->CTLR1 = 0;
	RCC->APB2PCENR &= ~RCC_APB2Periph_TIM1;
	funPinMode(PIN_BUZ, GPIO_CFGLR_OUT_10Mhz_PP);
	funDigitalWrite(PIN_BUZ, FUN_LOW);
}

// ---------- Сценарій ----------

// Трикутна «хвиля» яскравості активного світлячка за час ноти; решта ледь жевріють.
static void play_note_with_lights(const note_t *n, uint8_t active)
{
	buzzer_tone(n->hz);
	uint8_t dim = 2;
	for (uint16_t t = 0; t < n->ms; t++) {
		uint16_t half = n->ms / 2;
		uint16_t pos = (t < half) ? t : (n->ms - t);
		uint8_t peak = (uint8_t)((uint32_t)pos * (PWM_LEVELS - 1) / (half ? half : 1));
		uint8_t l[3] = {dim, dim, dim};
		l[active] = (n->hz == 0) ? dim : peak;
		leds_pwm_frame(l[0], l[1], l[2]);
	}
}

static void fade_out_all(uint16_t ms)
{
	for (uint16_t t = 0; t < ms; t++) {
		uint8_t lvl = (uint8_t)((uint32_t)(ms - t) * (PWM_LEVELS - 1) / ms);
		leds_pwm_frame(lvl, lvl, lvl);
	}
	leds_write(0, 0, 0);
}

static void play_show(void)
{
	buzzer_init();
	for (uint8_t i = 0; i < MELODY_LEN; i++) {
		play_note_with_lights(&melody[i], i % 3);
	}
	buzzer_off();
	fade_out_all(1000);
}

// Заводський самотест: усі LED по черзі + короткий біп. Видно і чути, що кожен компонент запаяний.
static void self_test(void)
{
	leds_write(1, 0, 0); Delay_Ms(150);
	leds_write(0, 1, 0); Delay_Ms(150);
	leds_write(0, 0, 1); Delay_Ms(150);
	leds_write(0, 0, 0);
	buzzer_init();
	buzzer_tone(2093);
	Delay_Ms(120);
	buzzer_off();
}

// ---------- Живлення і сон ----------

static void gpio_init(void)
{
	funGpioInitAll();

	// Невиведені на корпус SOP-8 піни -> вхід з підтяжкою, щоб не «плавали» і не їли струм у сні.
	GPIOA->CFGLR = 0x88888888;
	GPIOC->CFGLR = 0x88888888;
	GPIOD->CFGLR = 0x88888888;
	GPIOA->OUTDR = 0;
	GPIOC->OUTDR = 0;
	GPIOD->OUTDR = 0;

	// Ці піни зварені на одному виводі з активними — тільки вхід без підтяжки.
	funPinMode(PA1, GPIO_CFGLR_IN_FLOAT);  // pin 1 разом з PD6
	funPinMode(PD1, GPIO_CFGLR_IN_FLOAT);  // pin 8 SWIO
	funPinMode(PD4, GPIO_CFGLR_IN_FLOAT);
	funPinMode(PD5, GPIO_CFGLR_IN_FLOAT);

	funPinMode(PIN_LED1, GPIO_CFGLR_OUT_10Mhz_PP);
	funPinMode(PIN_LED2, GPIO_CFGLR_OUT_10Mhz_PP);
	funPinMode(PIN_LED3, GPIO_CFGLR_OUT_10Mhz_PP);
	leds_write(0, 0, 0);

	funPinMode(PIN_BUZ, GPIO_CFGLR_OUT_10Mhz_PP);
	funDigitalWrite(PIN_BUZ, FUN_LOW);

	funPinMode(PIN_BTN, GPIO_CFGLR_IN_PUPD);
	funDigitalWrite(PIN_BTN, FUN_HIGH);  // підтяжка вгору; натиснута кнопка = 0
}

static void wake_on_button_init(void)
{
	// PC1 -> EXTI1 (порт C = 0b10), подія по спаду. Подія (EVENR), не переривання: досить для WFE.
	AFIO->EXTICR = (AFIO->EXTICR & ~(0b11 << (2 * 1))) | (0b10 << (2 * 1));
	EXTI->EVENR |= EXTI_Line1;
	EXTI->FTENR |= EXTI_Line1;

	PWR->CTLR |= PWR_CTLR_PDDS;   // глибокий сон = standby
	PFIC->SCTLR |= (1 << 2);      // SLEEPDEEP
}

static int button_pressed(void)
{
	return funDigitalRead(PIN_BTN) == 0;
}

static void wait_release(void)
{
	while (button_pressed()) {
		Delay_Ms(DEBOUNCE_MS);
	}
	Delay_Ms(DEBOUNCE_MS);
}

int main(void)
{
	SystemInit();
	RCC->APB2PCENR |= RCC_APB2Periph_AFIO;
	RCC->APB1PCENR |= RCC_APB1Periph_PWR;

	gpio_init();
	self_test();
	Delay_Ms(BOOT_WINDOW_MS);
	wake_on_button_init();

	for (;;) {
		__WFE();
		SystemInit();               // після standby тактування треба підняти заново
		EXTI->INTFR = EXTI_Line1;

		Delay_Ms(DEBOUNCE_MS);
		if (!button_pressed()) {
			continue;               // брязкіт або завада — спимо далі
		}
		play_show();
		wait_release();
	}
}
