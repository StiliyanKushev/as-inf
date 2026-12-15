"""AlexLab full-frame identity composite. Optional and separate from the main workflow."""
from pathlib import Path


class KeepScene:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "scene": ("IMAGE",),
                "edited": ("IMAGE",),
                "context_colour": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05}),
                "edge_px": ("INT", {"default": 14, "min": 0, "max": 64, "step": 1}),
            },
            "optional": {"manual_mask": ("MASK",)},
        }

    RETURN_TYPES=("IMAGE","MASK")
    RETURN_NAMES=("image","edit_area")
    FUNCTION="apply"
    CATEGORY="AlexLab"
    DESCRIPTION=("Use the entire generated photo for context. Keep the head and hair in the edit. "
                 "The rest of the output is copied from the original scene. Check the mask before use.")

    def apply(self, scene, edited, context_colour, edge_px, manual_mask=None):
        import numpy as np
        import torch
        from .keep import Heads, composite, fit_edit, soften

        def bgr(tensor):
            return np.ascontiguousarray(
                (tensor[:,:,:3].detach().cpu().float().numpy().clip(0,1)*255).round()
                .astype(np.uint8)[:,:,::-1])
        if not (scene.ndim==edited.ndim==4 and scene.shape[-1]==edited.shape[-1]==3):
            raise ValueError("Supply RGB images as scene and edit")
        n=max(len(scene),len(edited))
        if not n or any(len(x) not in (1,n) for x in (scene,edited)):
            raise ValueError("Scene and edit batch sizes must match or use one shared input")
        if manual_mask is None:
            import folder_paths
            net=Heads(Path(folder_paths.models_dir)/"alexlab")
        elif manual_mask.ndim!=3 or manual_mask.shape[1:3]!=scene.shape[1:3] or len(manual_mask) not in (1,n):
            raise ValueError("Draw the mask on the generated scene at its original resolution")
        imgs,alphas=[],[]
        for i in range(n):
            original=scene[i%len(scene)].detach().cpu()
            base=bgr(original)
            edit=fit_edit(base,bgr(edited[i%len(edited)]))
            if manual_mask is None:
                m,_,_=net.trace(base,edit)
            else:
                m=(manual_mask[i%len(manual_mask)].detach().cpu().numpy()>.5)
            alpha=soften(m,edge_px)
            result=composite(base,edit,alpha,context_colour)
            img=torch.from_numpy(result[:,:,::-1].copy()).float()/255.
            area=torch.from_numpy(alpha)
            imgs.append(torch.where(area[:,:,None]>0,img,original))
            alphas.append(area)
        return torch.stack(imgs),torch.stack(alphas)


NODE_CLASS_MAPPINGS={"ASInfKeepScene":KeepScene}
NODE_DISPLAY_NAME_MAPPINGS={"ASInfKeepScene":"AlexLab · Keep generated scene"}
