"""Pure data transformations shared by the offline audit and the preparation UI."""
import re
import json
from hashlib import sha256


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False,
                             separators=(",",":")).encode()).hexdigest()


def slots(existing, count, limit):
    if (type(count) is not int or count<1 or type(limit) is not int or len(existing)+count>limit
            or any(type(s) is not int or s<0 or s%1000 for s in existing)):
        raise ValueError("槽位无效或超出剩余额度")
    start=max(existing,default=-1000)+1000
    return [start+i*1000 for i in range(count)]


def expand(text, constants):
    for _ in range(5):
        for key,value in constants.items():
            text=text.replace("{"+key+"}",value)
            if len(text)>64000:
                raise ValueError("展开长度超限")
        if not re.search(r"\{[A-Z][A-Z0-9_]*\}", text):
            return text
    raise ValueError("存在未解析或循环引用的变量")


def graph(models,face,prompt,negative,seed,prefix,skeleton,strength):
    def node(kind,**inputs):
        return {"class_type":kind,"inputs":inputs}
    result={
        "1":node("UNETLoader",unet_name=models["UNet"],weight_dtype="default"),
        "2":node("CLIPLoader",clip_name=models["CLIP"],type="qwen_image",device="default"),
        "3":node("VAELoader",vae_name=models["VAE"]),
        "20":node("LoadImage",image=face),
        "5":node("TextEncodeQwenImage21",clip=["2",0],vae=["3",0],prompt=prompt,
                 negative_prompt=negative,resolution=0,**{"images.image_1":["20",0]}),
        "100":node("LoraLoaderModelOnly",model=["1",0],lora_name=models["LORA6"],strength_model=1.0),
        "6":node("CFGGuider",model=["110" if skeleton else "100",0],positive=["5",0],negative=["5",1],cfg=1.0),
        "7":node("RandomNoise",noise_seed=seed),
        "8":node("KSamplerSelect",sampler_name="euler"),
        "9":node("ManualSigmas",sigmas=models["SIGMAS"]),
        "11":node("SamplerCustomAdvanced",noise=["7",0],guider=["6",0],sampler=["8",0],
                  sigmas=["9",0],latent_image=["5",2]),
        "12":node("VAEDecode",samples=["11",0],vae=["3",0]),
        "13":node("SaveImage",filename_prefix=prefix,images=["12",0])
    }
    if skeleton:
        result["22"]=node("LoadImage",image=skeleton)
        result["120"]=node("ModelPatchLoader",name=models["CN_SKEL"])
        result["110"]=node("QwenImageDiffsynthControlnet",model=["100",0],model_patch=["120",0],
                           vae=["3",0],image=["22",0],strength=strength)
    return result


def render(source, code, char, arm=None):
    shot=source["shots"][code]
    role=source["characters"][char]
    blue=role["look"]=="blue"
    constants=dict(source["constants"])
    outfit=source["OUTFIT"].copy()
    if blue:
        outfit={k:v.replace("淡粉","浅蓝") for k,v in outfit.items()}
        outfit["TOPN"]="浅蓝"
        outfit["TOPC"]=source["TOPC_BLUEFIX"]
    if char!="04":
        outfit["HAIR"]=role["hair"]
    constants.update(outfit)
    body=shot["body"]
    if blue:
        for old,new in source["BLUE_ARMS"]["fix"]:
            constants={k:v.replace(old,new) for k,v in constants.items()}
            body=body.replace(old,new)
    tail=source["tail"]
    if code in source["LIQ_SHOTS"]:
        tail=tail.replace(source["DRY_TAIL"],source["WET_TAIL"])
    prompt=expand(source["head"],constants)+expand(body,constants)+tail
    neg=source["negative"]
    if shot["extra"]:
        neg+="，"+expand(shot["extra"],constants).strip("，")
    return prompt,neg


def fields(expected, actual, prefix=""):
    if isinstance(expected,dict) and isinstance(actual,dict):
        for key in sorted(set(expected)|set(actual)):
            path=(prefix+"."+key).strip(".")
            if key not in expected or key not in actual:
                yield path
            else:
                yield from fields(expected[key],actual[key],path)
    elif expected!=actual:
        yield prefix

