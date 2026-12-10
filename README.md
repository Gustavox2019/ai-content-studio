# AI Content Studio Cloud
1. Crea un repositorio privado en GitHub y sube el contenido de esta carpeta, incluidos los archivos ocultos.
2. En https://share.streamlit.io/ conecta GitHub y crea una aplicación desde el repositorio, rama main, archivo app.py.
3. En Advanced settings > Secrets pega el contenido de secrets.example.toml, configura una contraseña larga y tus claves/modelos. No subas secretos reales a GitHub.
4. Deploy. Usa el enlace generado y restringe el acceso desde la configuración de Streamlit cuando esté disponible.

Los proyectos y archivos son temporales por sesión; descarga guiones y MP4. No incluye Supabase todavía. El renderizado utiliza FFmpeg en el servidor y está sujeto a límites de recursos. Las API pueden tener costes independientes. No incluye publicación automática ni generación de clips animados. No se ha probado el despliegue remoto ni las API reales.
