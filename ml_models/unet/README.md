# Offline Sentinel-1 SAR U-Net Flood Segmentation Pipeline (`ml_models/unet/`)

This directory holds the **offline training pipeline** for Sentinel-1 SAR flood-extent segmentation (`VV`, `VH` bands -> binary water mask). Runtime inference on Render (`512 MB` RAM, no PyTorch) uses exported tiny ONNX/NumPy weights behind `UNET_ENABLED=false`.

---

## 1. Dataset Download Steps (Sen1Floods11)

1. Install Google Cloud CLI (`gsutil`) or download via Sen1Floods11 GitHub (`https://github.com/cloudtostreet/Sen1Floods11`).
2. Fetch hand-labelled Sentinel-1 chips & flood masks:
   ```bash
   gsutil -m cp -r gs://sen1floods11/v1.1/data/flood_events/HandLabeled/S1Hand ml_models/unet/data/images/
   gsutil -m cp -r gs://sen1floods11/v1.1/data/flood_events/HandLabeled/LabelHand ml_models/unet/data/masks/
   ```
3. Expected folder layout:
   ```text
   ml_models/unet/data/
     images/   # GeoTIFF or .npy (2 channels: VV, VH; 512x512)
     masks/    # GeoTIFF or .npy (single channel: 0=dry, 1=water, -1=nodata)
   ```

---

## 2. Training & Export

```bash
python ml_models/unet/train_unet.py --data-dir ml_models/unet/data --out backend/models/unet_flood.onnx
```

- **Estimated Training Time:** ~45 minutes on 1x NVIDIA T4 GPU (`50` epochs, `446` Sen1Floods11 hand-labelled chips); ~6 hours on 8-core CPU.
- **No synthetic training:** `train_unet.py` exits immediately if `ml_models/unet/data/images/` is empty.
