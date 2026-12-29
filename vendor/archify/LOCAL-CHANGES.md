# Adaptación local de las tarjetas

Se conserva el motor Archify 3.2.0 y sus licencias. En los renderizadores de árbol y cronología se añadieron opciones de tamaño optativas `layout.cardHeight` y `layout.cardWidth` (esta última sólo para cronología). Permiten reservar las dimensiones de una tarjeta interactiva sin simular texto de relleno. Sin esas opciones, la geometría original permanece intacta. El contenido de las tarjetas pertenece al visor de la bitácora, en `web/map_bridge.js`.

Los esquemas documentan las dimensiones y el adaptador de validación verifica su rango (0–500) antes de validar el resto con los validadores compilados originales. No se desactiva la validación del diagrama.
