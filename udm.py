from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional
import json
import re

app = FastAPI(title="Mock UDM - 3GPP TS 29.503")

@app.exception_handler(404)
async def custom_404_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=404,
        content={
            "cause": "RESOURCE_NOT_FOUND",
            "invalidParams": [{"param": request.url.path, "reason": "The requested resource or API version does not exist on this UDM"}]
        },
        media_type="application/problem+json"
    )

SUBSCRIBERS_DB = {
    "imsi-901700000000001": [
        {
            "singleNssai": {
                "sst": 1,
                "sd": "000001"
            },
            "dnnConfigurations": {
                "internet": {
                    "pduSessionTypes": {
                        "defaultSessionType": "IPV4V6"
                    },
                    "sscModes": {
                        "defaultSscMode": "SSC_MODE_1"
                    },
                    "5gQosProfile": {
                        "5qi": 9,
                        "arp": {
                            "priorityLevel": 8,
                            "preemptCap": "NOT_PREEMPT",
                            "preemptVuln": "NOT_PREEMPTABLE"
                        }
                    },
                    "sessionAmbr": {
                        "uplink": "1 Gbps",
                        "downlink": "1 Gbps"
                    }
                }
            }
        }
    ]
}

@app.get("/nudm-sdm/v1/{supi}/sm-data")
def get_sm_data(
    supi: str, 
    # The alias name is TS 29.503 compliant
    snssai: Optional[str] = Query(None, alias="single-nssai"), 
    dnn: Optional[str] = None
):
    # 1. Validation of the SUPI pattern
    if not re.match(r"^(imsi-|nai-|gci-|gli-).+", supi):
        return JSONResponse(
            status_code=400,
            content={
                "cause": "MANDATORY_IE_INCORRECT",
                "invalidParams": [{"param": "supi", "reason": "Provided identifier does not match standard SUPI format pattern"}]
            },
            media_type="application/problem+json"
        )

    # 2. Check if the subscriber exists or not
    if supi not in SUBSCRIBERS_DB:
        return JSONResponse(
            status_code=404,
            content={
                "cause": "USER_NOT_FOUND",
                "invalidParams": [{"param": "supi", "reason": "SUPI does not exist in UDM"}]
            },
            media_type="application/problem+json"
        )
    
    sub_data = SUBSCRIBERS_DB[supi]

    # 3. Filtering using NSSAI, and error code return compliant with 3GPP specs
    if snssai:
        try:
            parsed_snssai = json.loads(snssai)
        except json.JSONDecodeError:
            return JSONResponse(
                status_code=400,
                content={
                    "cause": "INVALID_QUERY_PARAM",
                    "invalidParams": [{"param": "single-nssai", "reason": "Malformed JSON syntax in single-nssai parameter"}]
                },
                media_type="application/problem+json"
            )
        
        req_sst = parsed_snssai.get("sst")
        req_sd = parsed_snssai.get("sd")

        # Validation of the SST value sst in [0, 255]
        if req_sst is not None and (not isinstance(req_sst, int) or not (0 <= req_sst <= 255)):
            return JSONResponse(
                status_code=400,
                content={
                    "cause": "MANDATORY_IE_INCORRECT",
                    "invalidParams": [{"param": "single-nssai", "reason": "SST value must be an integer between 0 and 255"}]
                },
                media_type="application/problem+json"
            )

        matched_slice = []
        for item in sub_data:
            item_sst = item["singleNssai"].get("sst")
            item_sd = item["singleNssai"].get("sd")

            sst_match = (req_sst is None or item_sst == req_sst)
            
            if req_sd is not None:
                sd_match = (item_sd == req_sd)
            else:
                sd_match = True 

            if sst_match and sd_match:
                matched_slice.append(item)

        if not matched_slice:
            return JSONResponse(
                status_code=404,
                content={
                    "cause": "DATA_NOT_FOUND",
                    "invalidParams": [{"param": "single-nssai", "reason": "Requested slice not configured for subscriber"}]
                },
                media_type="application/problem+json"
            )
        sub_data = matched_slice

    # 4. DNN filtering
    if dnn:
        filtered_sub_data = []
        for entry in sub_data:
            if "dnnConfigurations" in entry and dnn in entry["dnnConfigurations"]:
                filtered_entry = entry.copy()
                filtered_entry["dnnConfigurations"] = {dnn: entry["dnnConfigurations"][dnn]}
                filtered_sub_data.append(filtered_entry)
        
        if not filtered_sub_data:
            return JSONResponse(
                status_code=404,
                content={
                    "cause": "DATA_NOT_FOUND",
                    "invalidParams": [{"param": "dnn", "reason": f"DNN '{dnn}' not found for subscriber"}]
                },
                media_type="application/problem+json"
            )
        sub_data = filtered_sub_data

    return sub_data

@app.get('/favicon.ico', include_in_schema=False)
async def favicon():
    return JSONResponse(status_code=204, content={})
