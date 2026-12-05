# Збірка: make CH32FUN=/шлях/до/ch32fun/ch32fun   (за замовчуванням ../../../ch32fun/ch32fun поруч із репозиторієм)
# Прошивка через WCH-LinkE: make flash
all : flash

TARGET := svetlyachok
TARGET_MCU ?= CH32V003
CH32FUN ?= $(abspath ../../../ch32fun/ch32fun)

include $(CH32FUN)/ch32fun.mk

flash : cv_flash
clean : cv_clean
