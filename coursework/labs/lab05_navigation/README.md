# Лабораторная работа 5. Навигация JetBot

## 1. Подготовить Nav2

На `jetbotj3` Nav2 для Humble уже входит в учебный образ `jetbot_full_ros2`. Проверить пакет из `~/robotics-course` командой `./dockers/scripts/ros.sh ros2 pkg prefix nav2_bringup`.

Файл [navigation_lab05.launch.py](launch/navigation_lab05.launch.py) запускает планировщик, контроллер, сглаживатели пути и скорости, сервер поведений, монитор столкновений и BT Navigator. Lifecycle manager активирует эти семь узлов. Имена плагинов и топики соответствуют ветке Humble. [Пример запуска Nav2 для Humble](https://github.com/ros-navigation/navigation2/blob/humble/nav2_bringup/launch/navigation_launch.py)

Скопировать launch и [параметры](config/nav2_lab05_params.yaml) в одноимённые каталоги `~/robotics-course/ros2_ws/src/jetbot_bringup` на роботе. Скопировать файл [rviz_relay.py](rviz_relay.py) в `~/robotics-course/data/.runtime/lab05/` на роботе. В контейнере он доступен в `/course/runtime/lab05/`.

Собрать только изменённый пакет на JetBot.

```bash
cd ~/robotics-course
./dockers/scripts/ros.sh bash -c 'cd /home/app/ros2_ws && colcon build --packages-select jetbot_bringup --executor sequential'
```

## 2. Проверить карты и планирование

Запустить штатные драйверы и один экземпляр SLAM из [ЛР 4](../lab04_mapping/README.md). При локализации по сохранённой карте выставить фактическую позу JetBot. Nav2 использует цепочку `map → odom → base_footprint → lidar_link` и одометрию `/diffbot_base_controller/odom`.

```bash
./dockers/scripts/ros.sh ros2 launch jetbot_bringup navigation_lab05.launch.py
```

Дождаться сообщения `Managed nodes are active`. В этом запуске выход скорости доступен в `/lab05/cmd_vel_check`. Глобальная costmap получает сетку `/map` через `static_layer`. Локальная costmap в `odom` обновляет `voxel_layer` по `/scan`.

На Mac из корня проекта открыть реле в одном терминале.

```bash
export ROS_DOMAIN_ID=85 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_STATIC_PEERS=
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
pixi run --manifest-path tools/ros-jazzy/pixi.toml --as-is \
  python labs/lab05_navigation/rviz_relay.py laptop --target jetbot@192.168.50.206
```

Во втором терминале на Mac запустить RViz в том же локальном домене.

```bash
export ROS_DOMAIN_ID=85 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST ROS_STATIC_PEERS=
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
pixi run --manifest-path tools/ros-jazzy/pixi.toml --as-is \
  rviz2 -d labs/lab05_navigation/navigation.rviz
```

Во вкладке Displays переключать слои «Глобальная costmap» и «Локальная costmap». Сверить препятствия со сканом, а при локализации по сохранённой карте уточнить позу через **2D Pose Estimate**. Для проверки планирования можно поставить цель в известной свободной области через **2D Goal Pose** и посмотреть линию `/plan`. [Обработка цели из RViz в Nav2 Humble](https://github.com/ros-navigation/navigation2/blob/humble/nav2_bt_navigator/src/navigators/navigate_to_pose.cpp)

## 3. Выполнить пробный заезд

Установить JetBot на пол и сверить текущую позу и свободный участок на обеих costmap. Заменить диагностический запуск Nav2 на запуск с выходом через существующий `twist_mux`.

```bash
./dockers/scripts/ros.sh ros2 launch jetbot_bringup navigation_lab05.launch.py cmd_vel_topic:=/cmd_vel
```

На первый заезд поставить одну близкую цель через **2D Goal Pose**. Дождаться построения маршрута и проверить движение и остановку у цели. Конфигурация ограничивает продольную скорость значением 0,10 м/с и поворот значением 0,50 рад/с. Радиус корпуса 0,15 м задан для начальной настройки и подлежит сверке с габаритами.

Для отмены активной цели выполнить на JetBot.

```bash
./dockers/scripts/ros.sh ros2 service call /navigate_to_pose/_action/cancel_goal action_msgs/srv/CancelGoal '{}'
```

[Протокол первого заезда](results/01-nav2-check.md) · [Заезд с объездом ножки стола](results/02-behind-table-leg.md)
