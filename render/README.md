# Рендери й анімація

Потрібні KiCad 7 (Python-модуль `pcbnew`), бібліотека 3D-моделей `kicad-packages3d`, Blender 4.0, ffmpeg і Python-пакети `numpy`, `Pillow`, `OpenEXR`.

```sh
python3 export_vrml.py                                   # build/board.wrl + 3D-моделі деталей
blender -b -P scene.py -- board    build/board.png    1600 1000 192
blender -b -P scene.py -- hero     build/hero.png     1600 1000 320
blender -b -P scene.py -- exploded build/exploded.png 1200 1400 256
for m in dark led0 led1 led2; do
  blender -b -P scene.py -- $m build/anim_$m.exr 1280 800 384
done
python3 anim.py build build                              # кадри, melody.wav, GIF і MP4
```

Як зроблена анімація: світло додається лінійно, тому достатньо чотирьох рендерів. Перший рендер темний, у кожному з трьох інших світиться один LED. Кожен кадр рахується як `темний + Σ яскравість_i × (LED_i − темний)`. Яскравість і ноти по мілісекундах повторюють `play_show()` з `firmware/ch32v003/svetlyachok.c`. Звук синтезується як меандр зі шпаруватістю 1/4, як у `BUZ_DUTY_DIV`.

У KiCad 7 немає 3D-моделі JST PH S2B-PH-SM4-TB, тому `scene.py` малює спрощений корпус роз'єму за контуром F.Fab.
