three.js r187 is on the server and is the only library allowed. Load it as an ES module, exactly like this:

```html
<script type="importmap">{"imports": {"three": "./vendor/three.module.js", "three/addons/": "./vendor/addons/"}}</script>
<script type="module">
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
</script>
```

Y is up. Set `window.scene`, `window.camera` and `window.renderer`, and give objects the names the task lists (`object.name`).
