#!/usr/bin/env python3
"""
Script to automatically fix all audit_log() calls by adding missing categorie and resultat parameters.
"""
import re
import sys

def fix_audit_log_calls(file_path):
    """Fix all audit_log calls in a file by adding categorie and resultat if missing."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Pattern to match audit_log calls that DON'T have categorie parameter
    # We need to handle multi-line calls
    
    # Find all audit_log calls
    pattern = r'audit_log\s*\([^)]*\)'
    
    def fix_call(match):
        call = match.group(0)
        
        # Check if categorie is already present
        if 'categorie=' in call:
            return call  # Already has categorie, skip
        
        # Determine the category based on the action
        if any(x in call for x in ['password_reset', 'email_verified', 'user_registered', 'rate_limit', 'signature', 'otp']):
            categorie = 'security'
        else:
            categorie = 'business'
        
        # Determine the result based on context
        if 'failed' in call or 'rejected' in call or 'blocked' in call:
            resultat = 'failure'
        else:
            resultat = 'success'
        
        # Find the position to insert the new parameters
        # They should go after action but before payload
        
        # Check if this call already has a request parameter
        if 'request=' in call or ', request)' in call:
            # Insert before request
            call = call.replace(', request)', f', categorie="{categorie}", resultat="{resultat}", request)')
            call = call.replace(', request,', f', categorie="{categorie}", resultat="{resultat}", request,')
        elif 'payload=' in call:
            # Insert after payload
            call = re.sub(r'payload=([^,)]+)', rf'payload=\1, categorie="{categorie}", resultat="{resultat}"', call)
        else:
            # Insert before the closing parenthesis
            call = call[:-1] + f', categorie="{categorie}", resultat="{resultat}")'
        
        return call
    
    # This won't work for multi-line calls, so let's use a different approach
    # We'll process line by line
    
    lines = content.split('\n')
    i = 0
    output_lines = []
    
    while i < len(lines):
        line = lines[i]
        
        # Check if this line contains audit_log(
        if 'audit_log(' in line and 'categorie=' not in line:
            # This is a call without categorie
            # Collect the full call (might span multiple lines)
            call_lines = [line]
            paren_count = line.count('(') - line.count(')')
            
            j = i + 1
            while paren_count > 0 and j < len(lines):
                call_lines.append(lines[j])
                paren_count += lines[j].count('(') - lines[j].count(')')
                j += 1
            
            full_call = '\n'.join(call_lines)
            
            # Determine categorie and resultat
            if any(x in full_call for x in ['password_reset', 'email_verified', 'user_registered', 'rate_limit', 'signature', 'otp', 'login', 'logout']):
                categorie = 'security'
            else:
                categorie = 'business'
            
            if any(x in full_call for x in ['failed', 'rejected', 'blocked', 'cancelled', 'deleted']):
                resultat = 'failure'
            else:
                resultat = 'success'
            
            # Find where to insert the parameters
            # Look for the last parameter before request or before the closing )
            
            # Add the parameters on a new line before request= or before the last )
            if 'request=' in full_call or ', request)' in full_call:
                # Insert before request
                full_call = re.sub(r'(\s+)(request=)', rf'\1categorie="{categorie}",\n\1resultat="{resultat}",\n\1\2', full_call)
            elif full_call.strip().endswith(')'):
                # Find the last parameter and add after it
                # This is tricky with multi-line calls
                # Let's find the indentation of the closing paren
                closing_line = call_lines[-1]
                indent = len(closing_line) - len(closing_line.lstrip())
                
                # Insert before the closing )
                if len(call_lines) > 1:
                    # Multi-line call
                    call_lines[-1] = f'{" " * indent}categorie="{categorie}",\n{" " * indent}resultat="{resultat}"\n{closing_line}'
                else:
                    # Single line - insert before )
                    full_call = full_call[:-1] + f', categorie="{categorie}", resultat="{resultat}")'
            
            if len(call_lines) > 1:
                output_lines.extend(full_call.split('\n'))
            else:
                output_lines.append(full_call)
            
            i = j
        else:
            output_lines.append(line)
            i += 1
    
    return '\n'.join(output_lines)


if __name__ == '__main__':
    files_to_fix = [
        '/home/amanstou/SCINDONGO_IMMO_FINAL_UNIFIE/sales/views.py',
        '/home/amanstou/SCINDONGO_IMMO_FINAL_UNIFIE/api/views.py',
    ]
    
    for file_path in files_to_fix:
        try:
            print(f"Fixing {file_path}...")
            fixed_content = fix_audit_log_calls(file_path)
            
            # Backup original
            with open(file_path + '.bak', 'w', encoding='utf-8') as f:
                with open(file_path, 'r', encoding='utf-8') as orig:
                    f.write(orig.read())
            
            # Write fixed version
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(fixed_content)
            
            print(f"✅ Fixed {file_path}")
        except Exception as e:
            print(f"❌ Error fixing {file_path}: {e}")
            sys.exit(1)
    
    print("\n✅ All files fixed successfully!")
