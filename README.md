# dailypill-proyecto-programacion-1

## DailyPill v2.1

### IMPORTANTE
 dailypill 2.1 crea un archivo .json que guarda los datos del usuario, cada vez que se haga un commit >>PROCURAR<< borrarlo!!

### CAMBIOS
 +mejorada la interfaz para registrar medicamentos, evitando ambiguedades con un sistema mucho mas directo y dinamico

 +nuevos simbolos
    *flecha hacia arriba para indicar nuevo inventario
    *flecha roja para indicar registros (resta al inventario)
    *simbolo de suma en tratamientos activos para añadir mas inventario

 +nuevos devtools para testear sistema de notificaciones

### PARA HACER/PROBLEMAS
 hay una ambiguedad con las "cantidades disponibles". cuando pones un numero no se sabe si ese numero se cuenta en la unidad de medida de la dosis. en el caso de 1 tableta de dosis restaria 1 de la cantidad, que esta bien, pero cuando se traga de mg tambien se resta 1 de la cantidad, aunque tenga que ser 20mg o mas. hay que decidirnos que hace este apartado. por favor adjuntar solucion o fix en el nuevo readme

 mejorar interfaz para que tenga estetica de aplicacion de telefono y no parezca tan rudimentaria
 