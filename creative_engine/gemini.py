"""Bounded Gemini JSON calls; no prompt, key, or provider body in logs."""
import base64,json,os,re,time,urllib.request,urllib.error,http.client,ssl,socket
from .render import raster
from .layout import validate
from .editorial import BRIEF,REVIEW,validate_concept
from .references import load_profile
from .quality import CRITERIA,validate_evidence
from .vision import summarize
from .art_direction import DIRECTOR,EXECUTOR,IDEA,validate_direction,enforce_direction

CONTRACT="""Canvas 1000x1500. Return a JSON layout with concept (the seven fields defined in the brief), background (#RRGGBB) and elements (2-16 objects, back to front). Every element has type,x,y,width,height in pixels. image: source (provided asset ID),fit (contain or cover), optional radius, focus_x/focus_y (0-100 percent image crop focus). text: text (English, max 180 chars),font (serif, sans-serif, editorial-serif, modern-serif, modern-sans, clean-sans, condensed),size (24-140 px),color (#RRGGBB),align (left/center/right),optional weight (400/500/600/700/800), italic (boolean), tracking (-3 to 12), leading (0.9-1.8), valign (top/middle/bottom). rect: color, optional radius, opacity (0-1). gradient: color,end_color,angle (0-360), optional opacity,end_opacity (0-1), radius. At least one image and text; all elements inside canvas. Advanced renderer-owned primitives: image clip (none, ellipse, arch); text optional stroke (#RRGGBB), stroke_width 0-3; shape: shape (ellipse, diamond, triangle, arch, rule), color, optional opacity, stroke, stroke_width 0-12; path: points (2-24 pairs of numeric coordinates in 0-100 within the element), color, optional opacity, stroke, stroke_width 0-12, closed boolean. No arbitrary HTML, code or URLs. Use advanced primitives only where they serve the specific editorial idea; avoid decorative clutter and oversized opaque overlays."""
class ProviderError(RuntimeError): pass
class BudgetError(RuntimeError): pass
class Gemini:
    def __init__(self,allow_api=False,max_calls=1,max_input_bytes=18_000_000,max_output_tokens=4096,daily_budget=None,transient_retry=0,reference_profile=None,fallback_model=None):
        if allow_api is not True: raise PermissionError("Explicit API authorization required")
        self.key=os.environ.get("GEMINI_API_KEY")
        if not self.key: raise RuntimeError("GEMINI_API_KEY missing")
        self.model=os.environ.get("GEMINI_MODEL","gemini-3.8-flash")
        if not re.fullmatch(r"gemini-[a-z0-9.-]+",self.model): raise ValueError("Invalid model id")
        if type(max_calls) is not int or not 1<=max_calls<=200: raise ValueError("Invalid request budget")
        self.fallback_model=fallback_model
        if fallback_model is not None and (fallback_model not in ("gemini-3.5-flash-lite","gemini-3.6-flash") or fallback_model==self.model): raise ValueError("Invalid approved fallback model")
        self.active_model=self.model;self.models_checked=False;self.events=[]
        self.max_calls=max_calls; self.calls=0; self.daily_budget=daily_budget
        if transient_retry not in (0,1): raise ValueError('At most one transient retry')
        self.transient_retry=transient_retry
        self.reference_profile=load_profile(reference_profile) if reference_profile else None
        self.max_input_bytes=max_input_bytes; self.max_output_tokens=max_output_tokens
        self.usage={"promptTokenCount":0,"candidatesTokenCount":0,"thoughtsTokenCount":0,"totalTokenCount":0}
    def check_fallback(self):
        """Discover entitlement without a generation request; never log credentials."""
        if self.models_checked:return self.fallback_model is not None
        self.models_checked=True
        allowed=False;page=None
        try:
            for _ in range(5):
                url="https://generativelanguage.googleapis.com/v1beta/models?pageSize=100"
                if page:
                    from urllib.parse import quote
                    url+="&pageToken="+quote(page,safe="")
                request=urllib.request.Request(url,headers={"x-goog-api-key":self.key})
                with urllib.request.urlopen(request,timeout=20) as response:data=json.load(response)
                for model in data.get("models",[]):
                    if model.get("name")=="models/"+str(self.fallback_model) and "generateContent" in model.get("supportedGenerationMethods",[]):allowed=True;break
                if allowed:break
                page=data.get("nextPageToken")
                if not page:break
        except (OSError,ValueError,TypeError,AttributeError):
            allowed=False
        self.events.append({"stage":"model_discovery","model":self.fallback_model,"available":allowed})
        if not allowed:self.fallback_model=None
        return allowed
    def ask(self,prompt,assets,response_schema=None,operation="generation"):
        if self.calls>=self.max_calls: raise BudgetError("Request budget exhausted")
        if not 1<=len(assets)<=6: raise ValueError("Expected 1-6 authorized images")
        parts=[{"text":prompt}]
        for aid,path in assets.items():
            parts.extend([{"text":"Asset ID: "+aid},{"inlineData":{"mimeType":"image/png","data":base64.b64encode(raster(path)).decode()}}])
        payload={"contents":[{"role":"user","parts":parts}],"generationConfig":{"responseMimeType":"application/json","maxOutputTokens":self.max_output_tokens}}
        if response_schema is not None: payload["generationConfig"]["responseSchema"]=response_schema
        encoded=json.dumps(payload).encode()
        if len(encoded)>self.max_input_bytes: raise ValueError("Request too large")
        retries=0; switched=False
        def recover(model):
            nonlocal retries,switched
            if self.calls>=self.max_calls:return False
            if self.fallback_model and model!=self.fallback_model and not switched and self.check_fallback():
                self.active_model=self.fallback_model;switched=True
                return True
            if retries<self.transient_retry:
                retries+=1;time.sleep(3);return True
            return False
        while True:
            model=self.active_model
            request=urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",data=encoded,headers={"x-goog-api-key":self.key,"Content-Type":"application/json"},method="POST")
            if self.calls>=self.max_calls: raise BudgetError("Request budget exhausted")
            if self.daily_budget is not None: self.daily_budget.reserve()
            self.calls+=1
            try:
                with urllib.request.urlopen(request,timeout=90) as response:
                    data=json.load(response)
                self.events.append({"stage":"generation","operation":operation,"model":model,"http":200})
                break
            except urllib.error.HTTPError as exc:
                self.events.append({"stage":"generation","operation":operation,"model":model,"http":exc.code})
                if exc.code in (500,502,503,504) and recover(model):continue
                raise ProviderError(f"Gemini {operation}: HTTP {exc.code}; stopped") from None
            except (OSError,http.client.HTTPException,ValueError) as exc:
                cause=exc.reason if isinstance(exc,urllib.error.URLError) else exc
                if isinstance(cause,ssl.SSLError):
                    kind="tls_error";retryable=False
                elif isinstance(cause,socket.gaierror):
                    kind="dns_error";retryable=cause.errno==socket.EAI_AGAIN
                elif isinstance(cause,TimeoutError):
                    kind="timeout";retryable=True
                elif isinstance(cause,(ConnectionError,http.client.IncompleteRead,http.client.RemoteDisconnected)):
                    kind="connection_interrupted";retryable=True
                elif isinstance(exc,(json.JSONDecodeError,UnicodeDecodeError)):
                    kind="invalid_response_encoding";retryable=True
                elif isinstance(exc,urllib.error.URLError):
                    kind="url_connection_error";retryable=True
                else:
                    kind="unexpected_transport_error";retryable=False
                self.events.append({"stage":"generation","operation":operation,"model":model,"error":kind,"retryable":retryable})
                if retryable and recover(model):continue
                raise ProviderError(f"Gemini {operation}: {kind}; stopped") from None
        if not isinstance(data,dict):raise ProviderError("Gemini malformed response object")
        for k in self.usage:
            v=(data.get("usageMetadata") or {}).get(k,0)
            if type(v) is int and v>=0: self.usage[k]+=v
        try:
            c=data["candidates"][0]
            if c.get("finishReason")!="STOP": raise ProviderError("Gemini incomplete response: "+str(c.get("finishReason","UNKNOWN"))[:40])
            return json.loads("".join(p.get("text","") for p in c["content"]["parts"] if not p.get("thought")))
        except (KeyError,IndexError,TypeError,ValueError,AttributeError):
            raise ProviderError("Gemini did not return complete JSON") from None
    def direct(self,product,assets,angle):
        context={"product":product,"editorial_angle":angle,"reference_principles":self.reference_profile,"local_image_analysis":summarize(assets)}
        schema={"type":"OBJECT","required":["photo_analysis","reader_insight","ranked_ideas"],"properties":{"photo_analysis":{"type":"STRING"},"reader_insight":{"type":"STRING"},"ranked_ideas":{"type":"ARRAY","minItems":3,"maxItems":3,"items":{"type":"OBJECT","required":list(IDEA),"properties":{k:{"type":"STRING"} for k in IDEA}}}}}
        return validate_direction(self.ask(DIRECTOR+"\nReference data: "+json.dumps(context,ensure_ascii=False),assets,response_schema=schema,operation="art_direction"),assets)
    def design(self,product,assets,angle,previous=None,feedback=None,idea=None):
        if idea is None:idea=self.direct(product,assets,angle)["ranked_ideas"][0]
        context={"product":product,"selected_art_direction":idea,"previous_layout":previous,"review_feedback":feedback,"reference_principles":self.reference_profile}
        plan=validate_concept(validate(self.ask(EXECUTOR+"\n"+CONTRACT+"\nReference data: "+json.dumps(context,ensure_ascii=False),assets,operation="layout"),assets),assets)
        enforce_direction(plan,idea)
        return plan
    def review(self,product,assets,plan,image,angle):
        prompt=REVIEW+""" You are a skeptical independent commissioning editor. The two previous rejected pins had an ordinary beige framed photo, generic headline and explanatory paragraph; reversing top and bottom did not improve them. An attractive photograph alone is not an attractive design. A technically valid but generic composition scores at most 5 for composition, click_intent and non_ad_aesthetic. Score 8-10 only when there is a specific observable visual decision beyond a blog/card arrangement, a distinctive readable hook, and an actual editorial reason to stop. Cite concrete visible evidence for each of the eight scores and describe the biggest weakness, even when accepting. Never reward the prompt or claimed strategy over the actual pixels. The rendered image is authoritative. If no reference profile is present, do not claim a comparison with reference images. Return only JSON with scores (composition,readability,product_fidelity,editorial_value,truthfulness,product_prominence,click_intent,non_ad_aesthetic: integers 0-10), blockers (array of short strings), feedback (short actionable string), verdict (accept or revise), evidence (one concrete visual observation per score key), biggest_weakness (specific string). Compare original photos and rendered pin; never claim that a score predicts actual clicks."""
        ref={"product":product,"angle":angle,"layout":plan,"reference_principles":self.reference_profile}
        schema={"type":"OBJECT","required":["scores","blockers","feedback","verdict","evidence","biggest_weakness"],"properties":{"scores":{"type":"OBJECT","required":list(CRITERIA),"properties":{k:{"type":"INTEGER","minimum":0,"maximum":10} for k in CRITERIA}},"blockers":{"type":"ARRAY","items":{"type":"STRING"}},"feedback":{"type":"STRING"},"verdict":{"type":"STRING","enum":["accept","revise"]},"evidence":{"type":"OBJECT","required":list(CRITERIA),"properties":{k:{"type":"STRING"} for k in CRITERIA}},"biggest_weakness":{"type":"STRING"}}}
        return validate_evidence(self.ask(prompt+json.dumps(ref,ensure_ascii=False),{**assets,"__rendered_pin__":image},response_schema=schema,operation="visual_review"))
def plan_design(product,assets,allow_api=False):
    return Gemini(allow_api=allow_api,max_calls=2).design(product,assets,"useful product editorial")
