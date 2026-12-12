'use strict';
document.querySelectorAll('[data-mcp-remote]').forEach(panel=>{
    const select=panel.querySelector('[name=remote_mode]');
    const update=()=>panel.querySelectorAll('[data-mcp-remote-for]').forEach(label=>{
        const hidden=label.dataset.mcpRemoteFor!==select.value;
        label.hidden=hidden;
        label.querySelector('input').disabled=hidden;
    });
    select.addEventListener('change',update);
    update();
});
document.querySelectorAll('.mcp-approval-option').forEach(option => {
    const input=option.querySelector('input[type=checkbox]'), badge=option.querySelector('[data-approval-on]');
    if (!input || !badge) return;
    input.addEventListener('change',()=>{
        badge.dataset.state=input.checked?'pending':'ok';
        badge.textContent=input.checked?badge.dataset.approvalOn:badge.dataset.approvalOff;
    });
});
document.querySelectorAll('[data-mcp-copy]').forEach(button => button.addEventListener('click', async () => {
    const input = document.getElementById(button.dataset.mcpCopy);
    const feedback = document.getElementById('mcp-copy-feedback');
    if (!input || !input.value || !feedback) return;
    try {
        await navigator.clipboard.writeText(input.value);
        feedback.textContent = feedback.dataset.copied;
    } catch {
        if(input.id==='mcp-pair-key')input.type='text';
        input.focus();
        input.select();
        feedback.textContent = feedback.dataset.select;
    }
}));

document.querySelectorAll('[data-mcp-pair]').forEach(panel => {
    const button=panel.querySelector('[data-mcp-pair-generate]');
    const status=panel.querySelector('[data-mcp-pair-status]');
    const result=panel.querySelector('[data-mcp-pair-result]');
    const field=panel.querySelector('#mcp-pair-key');
    const link=panel.querySelector('[data-mcp-pair-download]');
    let blob;
    const clear=()=>{if(blob)URL.revokeObjectURL(blob);blob=null;field.value='';field.type='password';link.removeAttribute('href');result.hidden=true;};
    const hex=bytes=>Array.from(new Uint8Array(bytes),byte=>byte.toString(16).padStart(2,'0')).join('');
    let endpoint;
    try { endpoint=new URL(panel.dataset.endpoint); } catch (_) { status.textContent=panel.dataset.http;return; }
    if(!window.isSecureContext || !window.crypto?.subtle || endpoint.protocol!=='https:' || endpoint.origin!==location.origin){
        status.textContent=panel.dataset.http;
        return;
    }
    button.disabled=false;
    window.addEventListener('pagehide',clear);
    button.addEventListener('click',async ()=>{
        clear();
        const peer=panel.querySelector('[data-mcp-pair-peer]').value.trim();
        const lan=panel.querySelector('[data-mcp-pair-lan]').value.trim();
        if(!/^[0-9a-fA-F:.]{2,45}$/.test(peer)||!(/^[0-9a-fA-F:.]{2,45}\/\d{1,3}$/.test(lan))){
            status.textContent=panel.dataset.invalid;
            return;
        }
        button.disabled=true;
        try{
            const key=hex(crypto.getRandomValues(new Uint8Array(32)));
            const key_sha256=hex(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(key)));
            const file=new Blob([JSON.stringify({format:1,endpoint:endpoint.href,peer,lan,key_sha256},null,2)+'\n'],
                {type:'application/json'});
            blob=URL.createObjectURL(file);
            link.href=blob;
            field.value=key;
            result.hidden=false;
            status.textContent=panel.dataset.ready;
        }catch(_){status.textContent=panel.dataset.invalid;}
        finally{button.disabled=false;}
    });
});
