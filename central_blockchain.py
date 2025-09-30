import time
import json
from hashlib import sha256
from flask import Flask, jsonify, request



class DataUnit: 
    def __init__(self, ordinal, operations_list, prev_data_hash, creation_time=None, counter_val=0):
        self.ordinal = ordinal 
        self.operations_list = operations_list 
        self.prev_data_hash = prev_data_hash
        self.creation_time = creation_time or time.time() 
        self.counter_val = counter_val 
        self.self_hash = self._calc_self_hash() 

    def _calc_self_hash(self):
        unit_details = {
            "ordinal": self.ordinal,
            "operations_list": self.operations_list,
            "prev_data_hash": self.prev_data_hash,
            "creation_time": self.creation_time,
            "counter_val": self.counter_val
        }
        unit_string = json.dumps(unit_details, sort_keys=True)
        return sha256(unit_string.encode()).hexdigest()

    def to_dictionary(self): 
        return {
            "ordinal": self.ordinal,
            "operations_list": self.operations_list,
            "prev_data_hash": self.prev_data_hash,
            "creation_time": self.creation_time,
            "counter_val": self.counter_val,
            "self_hash": self.self_hash
        }

class MainLedger: 
    def __init__(self, difficulty_level=2): 
        self.ledger_chain = [] 
        self.pending_operations = [] 
        self.difficulty_level = difficulty_level
        self._create_first_unit()

    def _create_first_unit(self): 
      
        first_unit = DataUnit(0, ["Initial Operation"], "0")
        first_unit.self_hash = self._perform_work_proof(first_unit) 
        self.ledger_chain.append(first_unit)

    @property
    def latest_unit(self): 
        return self.ledger_chain[-1]

    def _perform_work_proof(self, unit_to_prove): 
        unit_to_prove.counter_val = 0
        current_hash = unit_to_prove._calc_self_hash()
        required_prefix = '0' * self.difficulty_level
        while not current_hash.startswith(required_prefix):
            unit_to_prove.counter_val += 1
            current_hash = unit_to_prove._calc_self_hash()
        return current_hash

    def add_operation_to_pending(self, operation): 
        self.pending_operations.append(operation)
        return len(self.ledger_chain) + 1

    def process_new_unit(self):
        if not self.pending_operations:
            return None 

        new_unit = DataUnit(
            ordinal=self.latest_unit.ordinal + 1,
            operations_list=list(self.pending_operations),
            prev_data_hash=self.latest_unit.self_hash
        )
        
        
        final_hash = self._perform_work_proof(new_unit)
        new_unit.self_hash = final_hash


        if not self._verify_unit_integrity(new_unit):
             return None
        
        self.ledger_chain.append(new_unit)
        self.pending_operations = [] 
        return new_unit.ordinal

    def _verify_unit_integrity(self, candidate_unit): 
        if candidate_unit.prev_data_hash != self.latest_unit.self_hash:
            print("Unit previous hash mismatch!")
            return False
        
        if not candidate_unit._calc_self_hash().startswith('0' * self.difficulty_level):
            print("Unit hash does not meet difficulty requirements!")
            return False
        
        if candidate_unit._calc_self_hash() != candidate_unit.self_hash:
            print("Unit hash is incorrect!")
            return False
        return True

    def retrieve_unit_by_ordinal(self, ordinal_index): 
        if 0 <= ordinal_index < len(self.ledger_chain):
            return self.ledger_chain[ordinal_index].to_dictionary()
        return None

    def explore_ledger_units(self): 
        return [unit.to_dictionary() for unit in self.ledger_chain]

    def validate_ledger_chain(self): 
        for i in range(1, len(self.ledger_chain)):
            current_unit = self.ledger_chain[i]
            previous_unit = self.ledger_chain[i-1]
            
            if current_unit.prev_data_hash != previous_unit.self_hash:
                return False
            
            if not current_unit._calc_self_hash().startswith('0' * self.difficulty_level) or \
               current_unit._calc_self_hash() != current_unit.self_hash:
                return False
        return True



application = Flask(__name__) 
global_ledger = MainLedger(difficulty_level=3) 


@application.route("/ledger_units", methods=["GET"]) 
def list_ledger_units(): 
    response = {
        "chain_data": global_ledger.explore_ledger_units(), 
        "total_units": len(global_ledger.ledger_chain),
        "is_ledger_valid": global_ledger.validate_ledger_chain() 
    }
    return jsonify(response), 200

@application.route("/get_unit/<int:unit_ordinal>", methods=["GET"]) 
    unit = global_ledger.retrieve_unit_by_ordinal(unit_ordinal) 
    if unit:
        return jsonify(unit), 200
    return jsonify({"error_msg": "Unit not found"}), 404 

@application.route("/submit_operation", methods=["POST"]) 
def submit_operation_route(): 
    request_payload = request.json or {} 
    operation_content = request_payload.get("content", "") 
    if not operation_content:
        return jsonify({"error_msg": "Missing 'content' for operation"}), 400
    
    global_ledger.add_operation_to_pending(operation_content) 
    response = {"feedback_msg": "Operation added to pending list, awaiting processing."} 
    return jsonify(response), 201

@application.route("/process_unit", methods=["POST"]) 
def process_unit_route(): 
    processed_unit_ordinal = global_ledger.process_new_unit() 
    if processed_unit_ordinal is not None:
        unit = global_ledger.retrieve_unit_by_ordinal(processed_unit_ordinal)
        response = {
            "feedback_msg": "New unit successfully processed!", 
            "new_unit": unit 
        }
        return jsonify(response), 201
    else:
        response = {"feedback_msg": "No pending operations to process."}
        return jsonify(response), 200

@application.route("/current_status", methods=["GET"]) 
def get_current_status(): 
    return jsonify({
        "chain_length": len(global_ledger.ledger_chain), 
        "current_difficulty": global_ledger.difficulty_level, 
        "last_unit_hash": global_ledger.latest_unit.self_hash if global_ledger.ledger_chain else "N/A", 
        "pending_operations_count": len(global_ledger.pending_operations), 
        "is_ledger_currently_valid": global_ledger.validate_ledger_chain() 
    }), 200

@application.route("/validate_system", methods=["GET"]) 
def validate_system_integrity(): 
    is_valid_now = global_ledger.validate_ledger_chain() 
    response = {"system_is_valid": is_valid_now, "status_message": "Ledger chain is valid." if is_valid_now else "Ledger chain is NOT valid!"}
    return jsonify(response), 200


if __name__ == "__main__":
    application.run(debug=True, port=5000)