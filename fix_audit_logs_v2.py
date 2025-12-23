#!/usr/bin/env python3
"""
Script to fix all audit_log() calls by adding categorie and resultat parameters
Handles multi-line calls and various syntax patterns
"""

import re
import sys


def fix_audit_log_in_file(filepath):
    """Fix all audit_log calls in a file."""
    
    with open(filepath, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Backup original
    with open(filepath + '.original', 'w', encoding='utf-8') as f:
        f.write(content)
    
    # Pattern to match audit_log calls
    # This pattern handles multi-line calls
    pattern = r'(audit_log\s*\([^)]*(?:\([^)]*\)[^)]*)*\))'
    
    def replace_audit_call(match):
        call = match.group(0)
        
        # Skip if already has categorie
        if 'categorie=' in call:
            return call
        
        # Determine categorie and resultat
        call_lower = call.lower()
        if any(kw in call_lower for kw in ['password', 'email', 'login', 'logout', 'register', 'verify', 'auth', 'signature', 'otp', 'token']):
            categorie = 'security'
        else:
            categorie = 'business'
        
        if any(kw in call_lower for kw in ['fail', 'reject', 'cancel', 'delete', 'error', 'invalid']):
            resultat = 'failure'
        else:
            resultat = 'success'
        
        # Parse the call to insert parameters correctly
        # Pattern: audit_log(actor, obj, action, payload, request)
        #       or audit_log(actor, obj, action, payload=..., request=...)
        
        # Find the closing parenthesis
        # Insert categorie and resultat before it
        
        # Handle different patterns:
        # 1. audit_log(..., request)
        # 2. audit_log(..., request=...)
        # 3. audit_log(..., {...}, request)
        # 4. audit_log(..., payload={...}, request=...)
        
        # Strategy: Insert before the last occurrence of "request" parameter or before ")"
        
        if re.search(r',\s*request\s*\)', call):
            # Pattern: ..., request)
            new_call = re.sub(
                r',\s*(request)\s*\)',
                rf', categorie="{categorie}", resultat="{resultat}", request=\1)',
                call
            )
        elif re.search(r',\s*request\s*=', call):
            # Pattern: ..., request=...
            new_call = re.sub(
                r',\s*(request\s*=)',
                rf', categorie="{categorie}", resultat="{resultat}", \1',
                call
            )
        elif re.search(r',\s*self\.request\s*\)', call):
            # Pattern: ..., self.request)
            new_call = re.sub(
                r',\s*(self\.request)\s*\)',
                rf', categorie="{categorie}", resultat="{resultat}", request=\1)',
                call
            )
        elif re.search(r',\s*self\.request\s*,', call):
            # Pattern: ..., self.request,
            new_call = re.sub(
                r',\s*(self\.request)\s*,',
                rf', categorie="{categorie}", resultat="{resultat}", request=\1,',
                call,
                count=1
            )
        else:
            # No request parameter, just add before )
            new_call = re.sub(
                r'\)\s*$',
                rf', categorie="{categorie}", resultat="{resultat}")',
                call
            )
        
        return new_call
    
    # Apply the replacement
    fixed_content = re.sub(pattern, replace_audit_call, content, flags=re.DOTALL)
    
    # Write back
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(fixed_content)
    
    print(f"✅ Fixed {filepath}")
    return True


if __name__ == '__main__':
    files = [
        '/home/amanstou/SCINDONGO_IMMO_FINAL_UNIFIE/sales/views.py',
        '/home/amanstou/SCINDONGO_IMMO_FINAL_UNIFIE/api/views.py',
    ]
    
    for filepath in files:
        try:
            fix_audit_log_in_file(filepath)
        except Exception as e:
            print(f"❌ Error fixing {filepath}: {e}")
            import traceback
            traceback.print_exc()
            sys.exit(1)
    
    print("\n✅ All files fixed!")
