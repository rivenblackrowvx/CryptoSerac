"""Guion del modo demo (`python run.py --demo`).

Antes de ejecutar cada fase, el modo demo explica en 30 segundos QUÉ concepto
vamos a ver, con una analogía y en qué fijarse en la salida.
Al acabar, una frase con la idea que hay que llevarse.

Lo separamos del código que ejecuta el tour para poder revisar los textos
de un vistazo (y para que los tests comprueben que no falta ninguna fase).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Parada:
    fase: int
    pregunta: str            # la pregunta que responde la fase
    concepto: str            # la idea, en 2-3 frases cortas
    en_cristiano: str        # la analogía
    fijate: tuple[str, ...]  # qué mirar en la salida de la terminal
    conclusion: str          # la idea que hay que llevarse


INTRO = (
    "Un [bold]serac[/] es un bloque de hielo de un glaciar que parece sólido durante años "
    "y se derrumba de golpe, sin avisar.\n"
    "Eso le pasará a [bold]RSA[/] y a [bold]ECC[/] el día que llegue un ordenador cuántico capaz: el "
    "[bold]Q-Day[/].\n\n"
    "En este recorrido vemos, con código real que se ejecuta ahora mismo en esta máquina:\n"
    "  1. las matemáticas que sustituyen a RSA (retículos y NTT),\n"
    "  2. ML-KEM, el estándar post-cuántico del NIST (FIPS 203), hecho desde cero,\n"
    "  3. por qué RSA y ECC tienen fecha de caducidad,\n"
    "  4. cómo se rompe una implementación mal hecha midiendo solo el TIEMPO,\n"
    "  5. el intercambio híbrido X25519 + ML-KEM que ya usan Chrome, Cloudflare y Signal,\n"
    "  6. la demostración formal de que el diseño es seguro,\n"
    "  7. el inventario de la criptografía de MIS servidores, antes y después de endurecerlos,\n"
    "  8. y lo que cuesta todo esto en tiempo y en bytes.\n\n"
    "[dim]Proyecto educativo. No usar esta implementación en producción. Don't roll your own crypto.[/]"
)

PARADAS: tuple[Parada, ...] = (
    Parada(
        fase=2,
        pregunta="¿Qué matemáticas hay debajo de la criptografía post-cuántica?",
        concepto=(
            "ML-KEM no usa números primos gigantes como RSA: trabaja con [bold]polinomios[/] de 256 coeficientes, "
            "cada uno entre 0 y 3328 (q = 3329). Multiplicarlos 'a mano' cuesta 65.536 productos. La [bold]NTT[/] "
            "(la 'FFT' de los enteros) lo deja en unos 3.600."
        ),
        en_cristiano=(
            "multiplicar dos polinomios a mano es como comparar a cada alumno de una clase con todos los demás. La "
            "NTT los ordena primero en filas y solo compara a cada uno con su pareja: mismo resultado, muchísimo menos "
            "trabajo."
        ),
        fijate=(
            "que la NTT y la multiplicación ingenua dan EXACTAMENTE lo mismo (y también kyber-py);",
            "el factor de velocidad con n = 256 (unas 9 veces más rápida);",
            "que con polinomios muy pequeños la NTT pierde: tiene un coste fijo.",
        ),
        conclusion="La seguridad viene del problema Module-LWE (retículos); la NTT solo lo hace rápido.",
    ),
    Parada(
        fase=3,
        pregunta="¿Cómo acuerdan Alice y Bob una clave secreta que ni un ordenador cuántico pueda sacar?",
        concepto=(
            "Un [bold]KEM[/] (Key Encapsulation Mechanism) no cifra mensajes: sirve para que dos partes acaben con "
            "la misma clave de 32 bytes. Alice publica su clave pública; Bob 'encapsula' un secreto con ella; Alice "
            "lo 'desencapsula'. Si alguien manipula el mensaje, la [bold]transformada Fujisaki-Okamoto[/] lo detecta "
            "y devuelve una clave pseudoaleatoria (rechazo implícito)."
        ),
        en_cristiano=(
            "Alice reparte candados abiertos. Bob mete una llave en una caja, la cierra con uno de esos candados y la "
            "envía. Solo Alice puede abrirla. Si alguien cambia la caja por el camino, Alice no da error: saca una "
            "llave falsa, para no darle pistas al atacante."
        ),
        fijate=(
            "Alice y Bob terminan con la misma clave (✅ claves iguales);",
            "los vectores oficiales del NIST (ACVP) pasan todos en verde;",
            "el fuzzing: ciphertexts corruptos, cero excepciones, siempre clave de rechazo.",
        ),
        conclusion="Hemos implementado el estándar FIPS 203 y coincide bit a bit con los vectores del NIST.",
    ),
    Parada(
        fase=4,
        pregunta="¿Por qué hay que migrar YA si todavía no existe el ordenador cuántico?",
        concepto=(
            "RSA se apoya en que factorizar es difícil. Con un ordenador clásico, el tiempo crece de forma "
            "exponencial con el tamaño de la clave. El [bold]algoritmo de Shor[/], en un ordenador cuántico grande, lo "
            "hace en tiempo polinómico, y también rompe las curvas elípticas (ECC). Además, la criptografía falla "
            "a menudo por usarla mal (ECB, nonce repetido), no por las matemáticas."
        ),
        en_cristiano=(
            "[bold]harvest now, decrypt later[/]: un espía graba hoy tu tráfico cifrado y lo guarda en un cajón. "
            "Cuando tenga el ordenador cuántico, lo abre. Si tus secretos tienen que durar 10 años, el problema ya "
            "es de hoy."
        ),
        fijate=(
            "cómo crece el tiempo para romper RSA al subir unos pocos bits;",
            "Shor factorizando 15 y 21 en un simulador cuántico (Qiskit);",
            "el 'pingüino' ECB: cifrado, pero se sigue viendo la figura.",
        ),
        conclusion="Lo que se graba hoy con RSA/ECC se podrá leer el Q-Day: hay que migrar antes, no después.",
    ),
    Parada(
        fase=5,
        pregunta="¿Se puede romper un algoritmo perfecto solo midiendo cuánto tarda?",
        concepto=(
            "Un [bold]canal lateral[/] es información que se escapa por donde nadie miraba: el tiempo, el consumo, "
            "el ruido. En 2023, [bold]KyberSlash[/] mostró que el código de referencia de Kyber dividía entre q un "
            "valor secreto, y la división tarda distinto según el número. Medimos esa diferencia con el contador "
            "de ciclos, la detectamos con un [bold]test t de Welch (TVLA)[/] y recuperamos la clave."
        ),
        en_cristiano=(
            "es como adivinar el PIN de una caja fuerte escuchando cuánto tarda en sonar el 'clic' de cada número. "
            "La cerradura es buena; su forma de reaccionar la delata."
        ),
        fijate=(
            "|t| > 4,5 significa 'hay fuga' (en la versión con división sale disparado);",
            "la versión corregida (multiplicar y desplazar, constant-time) se queda por debajo de 4,5;",
            "el ataque: coeficientes de la clave recuperados con la versión vulnerable y azar con la corregida.",
        ),
        conclusion="Implementar bien importa tanto como el algoritmo: el código tiene que ser constant-time.",
    ),
    Parada(
        fase=6,
        pregunta="¿Cómo se protege hoy una conexión real frente al Q-Day?",
        concepto=(
            "Chrome, Cloudflare y Signal ya usan un intercambio [bold]híbrido[/]: X25519 (clásico, muy probado) + "
            "ML-KEM-768 (post-cuántico). La clave de sesión sale de mezclar los dos secretos con HKDF: para leer la "
            "conversación hay que romper LOS DOS. El servidor firma el handshake con ECDSA P-384 + ML-DSA-65 (también "
            "híbrida). Y qué se combina lo dice una línea de [bold]config/crypto_profile.toml[/]: crypto-agility."
        ),
        en_cristiano=(
            "una puerta con dos cerraduras de fabricantes distintos. Si mañana alguien copia la llave de una, la "
            "puerta sigue cerrada."
        ),
        fijate=(
            "el espía graba cuatro sesiones (clásica y perfiles A, B y C);",
            "llega el Q-Day: la sesión clásica se descifra entera 🔓, las híbridas no 🔒;",
            "si además cayera ML-KEM, se cambia una línea (A → C, con HQC) y se sigue 🔒.",
        ),
        conclusion="Híbrido = defensa en profundidad: aguanta aunque se rompa uno de los dos mundos.",
    ),
    Parada(
        fase=7,
        pregunta="¿Cómo sabemos que el DISEÑO del protocolo no tiene agujeros?",
        concepto=(
            "Con [bold]verificación formal[/]: describimos el protocolo en un lenguaje matemático y [bold]ProVerif[/] "
            "explora TODOS los ataques posibles de un atacante [bold]Dolev-Yao[/], que controla la red entera "
            "(lee, borra, cambia e inyecta mensajes), pero no puede romper la criptografía. Si encuentra un ataque, "
            "nos da la traza paso a paso."
        ),
        en_cristiano=(
            "los tests prueban unos cuantos casos; la verificación formal es como probar TODOS los movimientos de "
            "una partida de ajedrez a la vez."
        ),
        fijate=(
            "con Shor rompiendo curva y ECDSA, el perfil A sigue secreto y autenticado; con ML-KEM roto también, cae;",
            "el perfil C (HQC) y el perfil firmado (sin downgrade) aguantan a ese mismo atacante;",
            "las versiones rotas (sin firma, o solo ECDSA tras el Q-Day): ProVerif dibuja el hombre en medio.",
        ),
        conclusion="ProVerif demuestra el diseño, no el código: por eso también hacemos tests y la Fase 5.",
    ),
    Parada(
        fase=8,
        pregunta="¿Qué criptografía uso yo, y cuánta caería el día del Q-Day?",
        concepto=(
            "Antes de migrar hay que hacer [bold]inventario[/]: un [bold]CBOM[/] (Cryptography Bill of Materials, "
            "formato CycloneDX). El escáner pregunta a MIS servidores (solo los de la lista blanca) qué versiones de "
            "TLS, grupos, algoritmos SSH y claves ofrecen, y pone a cada cosa un semáforo según el ranking de la "
            "Fase 1. Lo hace contra un laboratorio local, antes y después de endurecerlo."
        ),
        en_cristiano=(
            "es la lista de la compra antes de la reforma: no puedes cambiar las cerraduras de casa si no sabes "
            "cuántas puertas tienes."
        ),
        fijate=(
            "la valla: un host que no está en config/allowed_hosts.toml se rechaza sin enviar ni un paquete;",
            "antes: TLS 1.0, P-256, SHA-1 y una clave privada con permisos 644, todo en rojo;",
            "después: ML-KEM híbrido en TLS (X25519MLKEM768) y en SSH (mlkem768x25519-sha256); cero rojos.",
        ),
        conclusion=(
            "Endurecer es sobre todo cambiar listas de algoritmos. Lo que sigue en ámbar son firmas: su relevo PQC "
            "aún no ha llegado a SSH ni a la web."
        ),
    ),
    Parada(
        fase=9,
        pregunta="¿Cuánto cuesta pasarse a post-cuántico?",
        concepto=(
            "Comparamos ML-KEM (512/768/1024) con RSA-2048/3072, X25519 y P-384 en tiempo y en tamaño. Nuestro "
            "ML-KEM es Python educativo, así que en tiempo lo comparamos con kyber-py; y para comparar en C usamos el "
            "ML-KEM de [bold]OpenSSL[/], tras comprobar que se entiende con el nuestro. En bytes, ML-KEM pierde."
        ),
        en_cristiano=(
            "cambiar de candado sale barato en tiempo, pero la llave nueva es más grande y no cabe en todos los "
            "llaveros (paquetes de red, tarjetas inteligentes, IoT)."
        ),
        fijate=(
            "C contra C: encapsular con ML-KEM-768 es más rápido que X25519 y mucho más que P-384;",
            "los bytes que viajan: ~1 KB de ML-KEM-768 frente a 32 B de X25519;",
            "la columna '¿Shor?': RSA y X25519 caen; ML-KEM aguanta.",
        ),
        conclusion="El reto de migrar no es la velocidad: son los tamaños, la compatibilidad y el inventario.",
    ),
)

CIERRE = (
    "[bold]Lo que nos llevamos[/]\n"
    "  • RSA y ECC caerán con Shor; lo grabado hoy se leerá mañana (harvest now, decrypt later).\n"
    "  • ML-KEM (FIPS 203) se basa en retículos, y no se conoce ningún ataque cuántico eficiente.\n"
    "  • Un algoritmo seguro con una implementación que filtra por tiempo no sirve de nada.\n"
    "  • Híbrido X25519 + ML-KEM: hay que romper los dos. ProVerif lo demuestra para el diseño.\n"
    "  • Migrar cuesta bytes, no tanto tiempo: empieza por el inventario criptográfico.\n\n"
    "Más: [bold]docs/conceptos.md[/] (guía en 10 minutos), [bold]docs/fase_X.md[/], "
    "[bold]web/index.html[/] y [bold]demo/final_demo.mp4[/]."
)


def parada(fase: int) -> Parada | None:
    return next((p for p in PARADAS if p.fase == fase), None)


def a_html(texto: str) -> str:
    """Pasa el marcado de rich ([bold]…[/]) a HTML, para reutilizar el guion en el dashboard."""
    import html
    import re

    seguro = html.escape(texto, quote=False)
    seguro = re.sub(r"\[bold\](.*?)\[/\]", r"<b>\1</b>", seguro)
    return re.sub(r"\[/?[a-z #0-9]*\]", "", seguro)


def a_texto(texto: str) -> str:
    """Quita el marcado de rich (para Markdown o texto plano)."""
    import re

    return re.sub(r"\[/?[a-z #0-9]*\]", "", texto)
