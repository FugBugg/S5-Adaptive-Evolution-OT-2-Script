
"""Minimal OT-2 API 2.26 PET directed-evolution protocol.

SUBSTRATE_1 is the original carbon source.
SUBSTRATE_2 and SUBSTRATE_3 are the carbon sources being evolved toward.
The GUI supplies parent source wells, OD600 values, and destination columns.
Step-1 and step-2 use separate destination plates.
"""

import json
import math
from opentrons import protocol_api

metadata = {
    "protocolName": "PET directed evolution - dynamic parent layout",
    "author": "User-configured",
    "description": "Explicit media, normalization, parent, and control transfers",
    "apiLevel": "2.26",
}

#==========================================================================================================================
# A) GUI Configuration
#==========================================================================================================================


GUI_CONFIG = {

    "experiment_label": "SUBSTRATE_1_TO_SUBSTRATE_2", #not needed
    "substrate_1_name": "EG",  #not needed
    "substrate_2_name": "TPA", #not really needed

    #########################BELOW THE USER NEEDS TO SPECIFY
    
    "target_od600": 0.05, 
    "parent_layout": [      
    {"parent": 1, "source_well": "A1", "od600": 1.0, "columns": [1]},
    {"parent": 2, "source_well": "A2", "od600": 1.0, "columns": [2]},
    {"parent": 3, "source_well": "A3", "od600": 1.0, "columns": [3]},

    ],

    "increment_concentrations":{
        "increment_1":{"SUBSTRATE_1": 0.45, "SUBSTRATE_2": 0.2, "SUBSTRATE_3": 0},
        "increment_2":{"SUBSTRATE_1": 0.35, "SUBSTRATE_2": 0.3, "SUBSTRATE_3": 0},},

        #although the code can accomodate either 1 or 2 increments, here we force 2 increments due to issues with minimum pipette volumes
    "SUBSTRATE_1_ONLY_concentrations":{"SUBSTRATE_1": 0.45, "SUBSTRATE_2": 0.0, "SUBSTRATE_3": 0},
    
    "stock_inputs": {
        "SUBSTRATE_1": {"concentration_mol_per_l": 1},
        "SUBSTRATE_2": {"concentration_mol_per_l": 1},
        "SUBSTRATE_3": {"concentration_mol_per_l": 1}},

    ###############################################ABOVE THE USER NEEDS TO SPECIFY ALWAYS


    #####BELOW THE USER CAN CHANGE BUT DOESN'T NEED TO
    "destination_volume_ul": 100.0,
    "media_volume_per_destination_well_ul": 80.0,
    "cell_volume_per_destination_well_ul": 20.0,
    "RESERVOIR_LABWARE": "4ti0131_12_reservoir_21000ul",
    "PLATE_LABWARE": "costar3370flatbottomtransparent_96_wellplate_200ul",
    "NORMALIZATION_PLATE_LABWARE": "costar3370flatbottomtransparent_96_wellplate_200ul",
    "NORMALIZATION_PLATE_SLOT": "9",
    "MULTI_TIP_LABWARE": "opentrons_96_tiprack_300ul",
    "SINGLE_TIP_LABWARE": "opentrons_96_tiprack_300ul",
    "MULTI_PIPETTE_NAME": "p300_multi_gen2",
    "SINGLE_PIPETTE_NAME": "p300_single_gen2",
    "MULTI_MOUNT": "left",
    "SINGLE_MOUNT": "right",
    "SOURCE_PLATE_SLOT": "4",
    "STEP_1_DESTINATION_PLATE_SLOT": "5",
    "STEP_2_DESTINATION_PLATE_SLOT": "6",
    "MEDIA_RESERVOIR_SLOT": "7",
    "MULTI_TIP_SLOT": "1",
    "MULTI_TIP_SLOT_2": "2",
    "MULTI_TIP_SLOT_3": "3",
    "SINGLE_TIP_SLOT": "8",
    "COMBINED_RESERVOIR_SLOT": "10",
    "MEDIA_RESERVOIR_WELLS": {
        "SUBSTRATE_1": "A1", "SUBSTRATE_2": "A2", "SUBSTRATE_3": "A3", "BUFFER": "A4",
    },
    "COMBINED_RESERVOIR_WELLS": {
        "CARBON_STEP_1": "A1", "CARBON_STEP_2": "A2", "SUBSTRATE_1_ONLY": "A3",
    },
    "NORMALIZATION_WELLS": ["A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11", "A12"],    
    "SAFETY_MEDIA": 2,
    "SAFETY_CELLS": 1.2,
    "FINAL_DESTINATION_VOLUME_UL": 100.0,
    "MEDIA_VOLUME_PER_WELL_UL": 80.0,
    "CELL_VOLUME_PER_WELL_UL": 20.0,
    "PIPETTE_MAX_VOLUME_UL": 300.0,

    #Additional variables
    "TOLERANCE": 1e-7,
    "RESERVOIR_MIX_VOLUME_UL": 300.0,
    "MIX_REPETITIONS_RESERVOIR": 3,
    "MIX_FACTOR": 0.75,
    "BLOW_OUT_ENABLED": True,
    "BLOW_OUT_HEIGHT_MM": 0.0,
    "ASPIRATE_RATE": 1,
    "ASPIRATE_RATE_FOR_POOLING":0.2,
    "DISPENSE_RATE": 1,
    "MIX_RATE": 1,
    "ASPIRATE_DEPTH_96PLATE": 1,
    "ASPIRATE_DEPTH_RESERVOIR":2,
    "DISPENSE_HEIGHT_MM": 2.0,
    "TOUCH_TIP_SPEED": 60, 
    "MIN_SOURCE_VOLUME_UL": 1.0,
    "MAX_SOURCE_WELL_VOLUME_UL": 200.0,
    "RESERVOIR_CELL_TRANSFER_DEPTH_MM": 2.0,
    "CONTROL_WELLS_PER_CONTROL": 2,
    
}


#==========================================================================================================================
# B) Defining Functions
#==========================================================================================================================

#===============================================================
#Validations
#===============================================================

def validate_well_name(well_name):   #checks that the well name from the GUI is in the form of letter-number (eg A1 or C9)
    if (
        not isinstance(well_name, str)
        or len(well_name) < 2
        or well_name[0].upper() not in "ABCDEFGH"
    ):
        raise ValueError("Well names must look like A1 or B6.")

    try:
        column_number = int(well_name[1:])
    except ValueError:
        raise ValueError("Well names must look like A1 or B6.")

    if column_number < 1 or column_number > 12:
        raise ValueError("Well column must be between 1 and 12.")

    
def validate_run_config(): #checks number of parents <=9, checks number of increments = 2, checks labware is properly named
    #checks each parent has at least 1 column, checks parentOD>0, columns cannot exceed 12 per plate, checks destination vol = 100
    parent_layout = GUI_CONFIG["parent_layout"]
    if not 1 <= len(parent_layout) <= 9:
        raise ValueError("parent_layout must contain between 1 and 9 parents.")
    if len(GUI_CONFIG["increment_concentrations"]) != 2:
        raise ValueError("increment_concentrations must contain exactly two conditions.")
    if "NORMALIZATION_PLATE_LABWARE" not in GUI_CONFIG:
        raise KeyError("NORMALIZATION_PLATE_LABWARE")
    if "NORMALIZATION_PLATE_SLOT" not in GUI_CONFIG:
        raise KeyError("NORMALIZATION_PLATE_SLOT")
    expected_column = 1
    total_parent_columns = 0
    for expected_parent, parent in enumerate(parent_layout, start=1):
        if parent["parent"] != expected_parent:
            raise ValueError("Parent numbers must start at 1 and be sequential.")
        if not parent["columns"]:
            raise ValueError("Every parent must have at least one destination column.")
        if parent["od600"] is None or parent["od600"] <= 0.0:
            raise ValueError("Every parent OD600 must be greater than zero.")
        validate_well_name(parent["source_well"])
        for column_number in parent["columns"]:
            if column_number != expected_column:
                raise ValueError("Parent columns must be sequential with no gaps.")
            expected_column += 1
            total_parent_columns += 1
    control_count = len(parent_layout) + 1
    control_well_count = (control_count* GUI_CONFIG["CONTROL_WELLS_PER_CONTROL"])
    control_columns = math.ceil(control_well_count / 8)
    if total_parent_columns + control_columns > 12:
        raise ValueError("Parent columns and control columns exceed the 12-column plate.")
    if (
        GUI_CONFIG["destination_volume_ul"]
        != GUI_CONFIG["FINAL_DESTINATION_VOLUME_UL"]):
        raise ValueError("destination_volume_ul must be 100 uL.")
    if abs(
        GUI_CONFIG["media_volume_per_destination_well_ul"]
        + GUI_CONFIG["cell_volume_per_destination_well_ul"]
        - GUI_CONFIG["FINAL_DESTINATION_VOLUME_UL"]) > GUI_CONFIG["TOLERANCE"]:
        raise ValueError("Media and cell volumes must total 100 uL per destination well.")

#===============================================================
#Transfer functions
#===============================================================
def transfer_to_combined( #used for moving from stock reservoir to combined/master-mix reservoir, has unique aspirate depth)
    pipette,source_well, destination_well, total_volume_ul,):
    if total_volume_ul <= 0.0:
        return

    if not pipette.has_tip:
        raise RuntimeError("transfer_to_combined() requires an attached tip.")

    #Divide Volume into volumes that can be transferred with the multi-channel pipette
    remaining_ul = total_volume_ul / 8.0                                    
    number_of_transfers = math.ceil(remaining_ul / pipette.max_volume)      
    transfer_volume_ul = remaining_ul / number_of_transfers                 

    if transfer_volume_ul < pipette.min_volume:
        raise ValueError("Combined-reservoir transfer is below pipette minimum volume.")

    #transfer the fluid
    for _ in range(number_of_transfers):
        pipette.aspirate(
            transfer_volume_ul,
            source_well.bottom(GUI_CONFIG["ASPIRATE_DEPTH_RESERVOIR"]),
            rate=GUI_CONFIG["ASPIRATE_RATE"],)
        
        pipette.dispense(
            transfer_volume_ul,
            destination_well.bottom(GUI_CONFIG["DISPENSE_HEIGHT_MM"]),
            rate=GUI_CONFIG["DISPENSE_RATE"],)

    if GUI_CONFIG["BLOW_OUT_ENABLED"]:
        pipette.blow_out(destination_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))

    pipette.touch_tip(destination_well, speed=GUI_CONFIG["TOUCH_TIP_SPEED"])


def transfer_to_destination_plate_from_reservoir( #moves from combined/master-mix to destination wells
    pipette,
    source_well,
    destination_wells,
    volume_ul,):
    if volume_ul <= 0.0 or not destination_wells:
        return
    if not pipette.has_tip:
        raise RuntimeError("transfer_to_destination_plate() requires an attached tip.")
    if volume_ul > pipette.max_volume:
        raise ValueError("Destination transfer exceeds pipette capacity.")

    for destination_well in destination_wells:
        pipette.aspirate(
            volume_ul,
            source_well.bottom(GUI_CONFIG["ASPIRATE_DEPTH_RESERVOIR"]),
            rate=GUI_CONFIG["ASPIRATE_RATE"],)
        pipette.dispense(
            volume_ul,
            destination_well.bottom(GUI_CONFIG["DISPENSE_HEIGHT_MM"]),
            rate=GUI_CONFIG["DISPENSE_RATE"],)
        if GUI_CONFIG["BLOW_OUT_ENABLED"]:
            pipette.blow_out(destination_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))
        pipette.touch_tip(destination_well, speed=GUI_CONFIG["TOUCH_TIP_SPEED"])


def transfer_to_destination_plate_from_96plate( #transfer fluid from one 96 well plate to the destination plate, 
    #uses aspirate_depth_96plate (1mm)
    pipette,
    source_well,
    destination_wells,
    volume_ul,):
    if volume_ul <= 0.0 or not destination_wells:
        return
    if not pipette.has_tip:
        raise RuntimeError("transfer_to_destination_plate() requires an attached tip.")
    if volume_ul > pipette.max_volume:
        raise ValueError("Destination transfer exceeds pipette capacity.")

    for destination_well in destination_wells:
        pipette.aspirate(
            volume_ul,
            source_well.bottom(GUI_CONFIG["ASPIRATE_DEPTH_96PLATE"]),
            rate=GUI_CONFIG["ASPIRATE_RATE"],)
        pipette.dispense(
            volume_ul,
            destination_well.bottom(GUI_CONFIG["DISPENSE_HEIGHT_MM"]),
            rate=GUI_CONFIG["DISPENSE_RATE"],)
        if GUI_CONFIG["BLOW_OUT_ENABLED"]:
            pipette.blow_out(destination_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))
        pipette.touch_tip(destination_well, speed=GUI_CONFIG["TOUCH_TIP_SPEED"])


def mix_normalization_column(pipette, normalization_plate, column_number, parent,): #mixing function for the OD-normalized bacteria wells
    
    normalization_well = normalization_plate.columns()[column_number - 1][0]
    number_of_destination_plates = len(GUI_CONFIG["increment_concentrations"])
    normalization_well_count = (
        (len(parent["columns"]) * 8) * number_of_destination_plates 
        + (GUI_CONFIG["CONTROL_WELLS_PER_CONTROL"]* number_of_destination_plates))
    normalization_volume_ul = (normalization_well_count * GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"] * GUI_CONFIG["SAFETY_CELLS"])
    normalization_volume_per_well_ul = (normalization_volume_ul / 8.0)
    mix_volume_ul = (normalization_volume_per_well_ul * GUI_CONFIG["MIX_FACTOR"])

    if mix_volume_ul < pipette.min_volume:
        raise ValueError("Normalization mix volume is below pipette minimum.")

    pipette.mix(
        repetitions=GUI_CONFIG["MIX_REPETITIONS_RESERVOIR"], #uses same reps as reservoirs
        volume=mix_volume_ul,
        location=normalization_well,
        rate=GUI_CONFIG["MIX_RATE"],)

    if GUI_CONFIG["BLOW_OUT_ENABLED"]:
        pipette.blow_out(normalization_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))


def mix_reservoir(pipette, reservoir_well): #function to mix reservoir
    if not pipette.has_tip:
        raise RuntimeError("mix_reservoir() requires an attached tip.")

    pipette.mix(
        repetitions=GUI_CONFIG["MIX_REPETITIONS_RESERVOIR"],
        volume=GUI_CONFIG["RESERVOIR_MIX_VOLUME_UL"],
        location=reservoir_well,
        rate=GUI_CONFIG["MIX_RATE"],)

    if GUI_CONFIG["BLOW_OUT_ENABLED"]:
        pipette.blow_out(reservoir_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))


def get_control_wells(destination_plate, parent_layout): #function that allocates the control wells on the destination plates
    total_parent_columns = 0
    for parent in parent_layout:
        total_parent_columns += len(parent["columns"])

    first_control_column = total_parent_columns + 1 #+1 because we want controls to start in the column after the last parent
    control_count = len(parent_layout) + 1 #per plate, each parent needs a control, then +1 for negative control
    available_control_wells = []

    for column_number in range(first_control_column, 13):
        for row_number in range(8):
            available_control_wells.append(
                destination_plate.columns()[column_number - 1][row_number])
    #creates list of well coordinates for all control wells --> [A4, B4, C4, D4 ...]

    control_wells = []
    for index in range(0, control_count * 2, 2):
        control_wells.append(
            available_control_wells[index:index + 2])
    #takes the available_control_wells list and turns it into a list of lists [[A4,B4],[C4,D4]...]

    if any(len(pair) != 2 for pair in control_wells):
        raise ValueError("Not enough wells available for control pairs.")
    #check that all controls contain two wells
    return control_wells


def prepare_media_reservoirs( #function that decides how much of each stock to transfer to the medium reservoir
    media_reservoir,
    combined_reservoir,
    p300_multi,
    carbon_step_1_volumes,
    carbon_step_2_volumes,
    substrate_1_only_volumes,):

    condition_wells_and_volumes = [
        (combined_reservoir[GUI_CONFIG["COMBINED_RESERVOIR_WELLS"]["CARBON_STEP_1"]], carbon_step_1_volumes),
        (combined_reservoir[GUI_CONFIG["COMBINED_RESERVOIR_WELLS"]["CARBON_STEP_2"]], carbon_step_2_volumes),
        (combined_reservoir[GUI_CONFIG["COMBINED_RESERVOIR_WELLS"]["SUBSTRATE_1_ONLY"]],substrate_1_only_volumes),
    ]

    # Uses one tip for all media preparation to save tips
    p300_multi.pick_up_tip()
    for destination_well, volumes in condition_wells_and_volumes:
        transfer_to_combined(
            p300_multi,
            media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["BUFFER"]],
            destination_well,
            volumes["BUFFER"],)

    for destination_well, volumes in condition_wells_and_volumes:
            transfer_to_combined(
                p300_multi,
                media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["SUBSTRATE_3"]],
                destination_well,
                volumes["SUBSTRATE_3"],)

    for destination_well, volumes in condition_wells_and_volumes:
            transfer_to_combined(
                p300_multi,
                media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["SUBSTRATE_2"]],
                destination_well,
                volumes["SUBSTRATE_2"],)

    for destination_well, volumes in condition_wells_and_volumes:
            transfer_to_combined(
                p300_multi,
                media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["SUBSTRATE_1"]],
                destination_well,
                volumes["SUBSTRATE_1"],)

    for destination_well, _ in condition_wells_and_volumes:
        mix_reservoir(p300_multi, destination_well)

    p300_multi.drop_tip()



#===============================================================
#Calculation function
#===============================================================
def media_mix_calculation(gui_config, i, n=None): #calculate the amounts of each substrate required in the master mix
    #calculating required volume of MM
    safety = gui_config["SAFETY_MEDIA"] #safety applied to prevent low volume pipetting errors

    if n is None:
        concentrations = gui_config[i]
    else:
        concentrations = gui_config[i][n]

    if i == "SUBSTRATE_1_ONLY_concentrations":
        safety = 3

    column_counter = sum(
        len(parent["columns"])
        for parent in gui_config["parent_layout"]
    )

    if i == "SUBSTRATE_1_ONLY_concentrations":
        total_well_number = (
            2
            * len(gui_config["parent_layout"])
            * len(gui_config["increment_concentrations"])
        )
    else:
        total_well_number = column_counter * 8 + 2

    MM_volume = (
        total_well_number
        * safety
        * gui_config["media_volume_per_destination_well_ul"]
    )

    #calculate volume of each substrate in MM
    substrate_volumes = {}
    for substrate in ("SUBSTRATE_1", "SUBSTRATE_2", "SUBSTRATE_3",):
        target_concentration = concentrations[substrate]
        stock_concentration = gui_config["stock_inputs"][substrate]["concentration_mol_per_l"]

        if target_concentration < 0.0:
            raise ValueError(
                "{} target concentration must be positive.".format(substrate))

        if stock_concentration <= 0.0:
            raise ValueError(
                "{} stock concentration must be positive.".format(substrate))

        substrate_volumes[substrate] = (
            target_concentration
            * MM_volume
            * gui_config["destination_volume_ul"]
            / (stock_concentration * gui_config["media_volume_per_destination_well_ul"]))

    buffer = MM_volume - sum(substrate_volumes.values())

    if buffer < -gui_config["TOLERANCE"]:
        raise ValueError(
            "Desired concentrations cannot be achieved with current stocks. "
            "Required stock volume: {:.2f} uL. Available media volume: "
            "{:.2f} uL.".format(sum(substrate_volumes.values()), MM_volume,))

    return {
        "SUBSTRATE_1": substrate_volumes["SUBSTRATE_1"],
        "SUBSTRATE_2": substrate_volumes["SUBSTRATE_2"],
        "SUBSTRATE_3": substrate_volumes["SUBSTRATE_3"],
        "BUFFER": max(0.0, buffer),
    }


def parent_OD_normalisation( #used to calculate the volume of cell stock and buffer used for the inoculation MM, allocates these volumes
    source_plate,
    normalization_plate,
    media_reservoir,
    p300_single,
    p300_multi,):

    normalization_data = []
    number_of_destination_plates = len(GUI_CONFIG["increment_concentrations"])

    for parent, normalization_column_number in zip(GUI_CONFIG["parent_layout"], range(1, len(GUI_CONFIG["parent_layout"]) + 1),):
        #for every parent in ["parent_layout"], it makes a list from 1 to however many parents, then zips parent(n) with column(n)
        normalization_well_count = (
            (len(parent["columns"]) * 8 * number_of_destination_plates)
            + (GUI_CONFIG["CONTROL_WELLS_PER_CONTROL"] * number_of_destination_plates))

        normalization_volume_ul = (
        normalization_well_count * GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"] * GUI_CONFIG["SAFETY_CELLS"])
            #needed to calculate parent_volume_ul but is not needed in normalization_data below
        parent_volume_ul = (
            (GUI_CONFIG["target_od600"] * GUI_CONFIG["destination_volume_ul"] * normalization_volume_ul)
            / (parent["od600"]* GUI_CONFIG["cell_volume_per_destination_well_ul"]))

        buffer_volume_ul = normalization_volume_ul - parent_volume_ul

        if buffer_volume_ul < 0.0:
            raise ValueError("The desired cell concentration cannot be achieved from the parent stock.")

        normalization_data.append({
            "parent": parent,   #e.g. parent 1
            "column_number": normalization_column_number,  #e.g. 1
            "normalization_volume": normalization_volume_ul,
            "parent_volume": parent_volume_ul,
            "buffer_volume": buffer_volume_ul,
    #calculates volumes of buffer and cell stock required for each parent
        })

    # Fill every normalization column with buffer first.
    p300_multi.pick_up_tip()
    for item in normalization_data:
        buffer_volume_per_well_ul = item["buffer_volume"] / 8.0

        if buffer_volume_per_well_ul > 0.0:
            normalization_column = normalization_plate.columns()[item["column_number"] - 1][0]
            #normalization_column is the top well in the column, of which buffer gets transported into
            transfer_to_destination_plate_from_reservoir(
                p300_multi,
                media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["BUFFER"]],
                [normalization_column],
                buffer_volume_per_well_ul,)
    p300_multi.drop_tip()

    # Add parent cells to each normalization column after all buffer is added.
    for item in normalization_data:
        parent = item["parent"]
        parent_volume_ul = item["parent_volume"]
        aliquot_volume_ul = parent_volume_ul / 8.0
        source_well = source_plate[parent["source_well"]]
        normalization_column = normalization_plate.columns()[item["column_number"] - 1]
            #e.g. parent 2 gets column_number = 2 which becomes python's [1] index which is truly column 2
        if parent_volume_ul > p300_single.max_volume:
            raise ValueError(
                "Parent-cell volume exceeds P300 single-channel capacity when trying to move parent into cell_normalization column.")

        p300_single.pick_up_tip()
            #mix the parent_source_well (where the parent comes from)
        p300_single.mix(
            repetitions=GUI_CONFIG["MIX_REPETITIONS_RESERVOIR"],
            volume=(min(parent_volume_ul, p300_single.max_volume))*GUI_CONFIG["MIX_FACTOR"],
            location=source_well,
            rate=GUI_CONFIG["MIX_RATE"],)
        
        p300_single.aspirate(
            parent_volume_ul,
            source_well.bottom(GUI_CONFIG["ASPIRATE_DEPTH_96PLATE"]),
            rate=GUI_CONFIG["ASPIRATE_RATE"],)

        for destination_well in normalization_column:
            p300_single.dispense(
                aliquot_volume_ul,
                destination_well.bottom(
                    GUI_CONFIG["DISPENSE_HEIGHT_MM"]),
                rate=GUI_CONFIG["DISPENSE_RATE"],)

        if GUI_CONFIG["BLOW_OUT_ENABLED"]:
            p300_single.blow_out(
                normalization_column[-1].top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"])
            )

        p300_single.drop_tip()

#===============================================================
#Functions to set up experiment
#===============================================================
def add_media_to_destination_plate( #including negative control (1 negative control (of 2 replicates) for each plate, placed in the first two available wells
    destination_plate,
    combined_reservoir, #master mix reservoirs
    media_reservoir, #stock reservoirs
    p300_multi,
    p300_single,
    media_condition_key,
):
    control_wells = get_control_wells(destination_plate, GUI_CONFIG["parent_layout"],)
    combined_well = combined_reservoir[GUI_CONFIG["COMBINED_RESERVOIR_WELLS"][media_condition_key]]
        #takes from the appropriate combined/master-mix reservoir well
    for parent in GUI_CONFIG["parent_layout"]: #[parent1, parent2, parent3]
        for column_number in parent["columns"]:  #["columns'] is in the form [1 , 2]
            destination_column = destination_plate.columns()[column_number - 1][0] #translates to python's [1] being column 2

            transfer_to_destination_plate_from_reservoir(
                p300_multi,
                combined_well,
                [destination_column],
                GUI_CONFIG["MEDIA_VOLUME_PER_WELL_UL"],)

    # Negative controls: 80 µL condition media + 20 µL buffer.
    p300_single.pick_up_tip()
    transfer_to_destination_plate_from_reservoir(
        p300_single,
        combined_well,
        control_wells[0], #takes the first item from the control_wells list in the form of = [[A1,B1], [C1,D1]...]
        GUI_CONFIG["MEDIA_VOLUME_PER_WELL_UL"],)
    transfer_to_destination_plate_from_reservoir(
        p300_single,
        media_reservoir[GUI_CONFIG["MEDIA_RESERVOIR_WELLS"]["BUFFER"]],
        control_wells[0],
        GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"],)
    p300_single.drop_tip()

    return control_wells


def add_positive_control_media(#setting up positive controls: contain only substrate_1, buffer and cells
    step_1_plate,
    step_2_plate,
    combined_reservoir,
    p300_single,):
    
    p300_single.pick_up_tip()
    for destination_plate in (
        step_1_plate,
        step_2_plate,):

        control_wells = get_control_wells( #finds which wells should contain controls
            destination_plate,
            GUI_CONFIG["parent_layout"],
        )
        combined_well = combined_reservoir[
            GUI_CONFIG["COMBINED_RESERVOIR_WELLS"][
                "SUBSTRATE_1_ONLY"
            ]
        ]
        for positive_control_wells in control_wells[1:]: #pipetting the Cpos medium into all the specified control wells, leaving out first wells for Cneg
            transfer_to_destination_plate_from_reservoir(
                p300_single,
                combined_well,
                positive_control_wells,
                GUI_CONFIG["MEDIA_VOLUME_PER_WELL_UL"],)

    p300_single.drop_tip()


def transfer_normalized_parents_to_both_plates(#inoculates experiment plates with inoculation MM. Achieves identical inoculation OD across all wells
    step_1_plate,
    step_2_plate,
    normalization_plate,
    p300_multi,):

    # One fresh multi tip per parent. The same tip is used for both plates.
    for parent, normalization_column_number in zip(GUI_CONFIG["parent_layout"], range(1, len(GUI_CONFIG["parent_layout"]) + 1),
    ):   #pairs each parent in parent_layout with a sequential normalization-plate column number e.g. parent1 gets column 1
        # note this is different to destination columns//each parent gets 1 normalization column
        source_column = normalization_plate.columns()[normalization_column_number - 1][0]

        p300_multi.pick_up_tip()

        # Mix once, immediately before this parent's transfers to both plates.
        mix_normalization_column(
            p300_multi,
            normalization_plate,
            normalization_column_number,
            parent,)

        for destination_plate in (step_1_plate, step_2_plate):
            for column_number in parent["columns"]:
                destination_column = destination_plate.columns()[column_number - 1][0]
                    #this turns GUI_CONFIG["columns"] from 1,2,3 into A1, A2, A3
                transfer_to_destination_plate_from_96plate(
                    p300_multi,
                    source_column,
                    [destination_column],
                    GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"],)
        p300_multi.drop_tip()


def pool_normalization_column_for_controls(#pools remaining inoculation MM of each parent to have enough for positive controls
    normalization_plate,
    normalization_column_number,
    pipette,
    ):
    normalization_column = normalization_plate.columns()[normalization_column_number - 1]

    destination_well = normalization_column[0]  # A
    source_wells = list(reversed(normalization_column[1:]))  # H to B

    transfer_ul = GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"]


    for source_well in source_wells:
        pipette.aspirate(
            transfer_ul,
            source_well.bottom(GUI_CONFIG["ASPIRATE_DEPTH_96PLATE"]), rate=GUI_CONFIG["ASPIRATE_RATE_FOR_POOLING"],)

        pipette.dispense(
            transfer_ul,
            destination_well.bottom(
                GUI_CONFIG["DISPENSE_HEIGHT_MM"]), rate=GUI_CONFIG["DISPENSE_RATE"],)

        if GUI_CONFIG["BLOW_OUT_ENABLED"]:
            pipette.blow_out(destination_well.top(GUI_CONFIG["BLOW_OUT_HEIGHT_MM"]))

        pipette.touch_tip(destination_well,speed=GUI_CONFIG["TOUCH_TIP_SPEED"],)

    mix_volume_ul = ( #includes mix factor ---> scroll right
        GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"] * GUI_CONFIG["CONTROL_WELLS_PER_CONTROL"] * len(GUI_CONFIG["increment_concentrations"]) * GUI_CONFIG["MIX_FACTOR"])

    if mix_volume_ul < pipette.min_volume:
        raise ValueError(
            "Pooling mix volume is below pipette minimum.")

    pipette.mix(   #mixes the pooled wells
        repetitions=GUI_CONFIG["MIX_REPETITIONS_RESERVOIR"],
        volume=mix_volume_ul,
        location=destination_well,
        rate=GUI_CONFIG["MIX_RATE"],
    )


def transfer_positive_control_cells_to_both_plates(# inoculates positive controls
    step_1_plate,
    step_2_plate,
    normalization_plate,
    p300_single,
):
    for parent in GUI_CONFIG["parent_layout"]:
        normalization_column_number = parent["parent"]
        #[parent_layout]: [parent1:1..., parent2:2..., parent3:3]// so it goes through every normalisation column
        source_well = normalization_plate.columns()[normalization_column_number - 1][0]
        #normalization_column = 1 becomes = [A1]
        p300_single.pick_up_tip()

        pool_normalization_column_for_controls(
            normalization_plate,
            normalization_column_number,
            p300_single,)

        for destination_plate in (step_1_plate, step_2_plate):
            control_wells = get_control_wells(destination_plate,GUI_CONFIG["parent_layout"],)
            positive_control_wells = control_wells[parent["parent"]]
            #uses parent number ["parent"] to get its control_well[n] index

            transfer_to_destination_plate_from_96plate(
                p300_single,
                source_well,
                positive_control_wells,
                GUI_CONFIG["CELL_VOLUME_PER_WELL_UL"],)
        p300_single.drop_tip()


#==========================================================================================================================
# C) Running the protocol
#==========================================================================================================================
def run(protocol: protocol_api.ProtocolContext):
    validate_run_config()
    #=============================================================================
    #fetching values from GUI, calculating necessary volumes with functions above
    #=============================================================================
    carbon_step_1_volumes = media_mix_calculation(
        GUI_CONFIG,
        "increment_concentrations",
        "increment_1",
    )
    carbon_step_2_volumes = media_mix_calculation(
        GUI_CONFIG,
        "increment_concentrations",
        "increment_2",
    )
    substrate_1_only_volumes = media_mix_calculation(
        GUI_CONFIG,
        "SUBSTRATE_1_ONLY_concentrations",
        None,
    )

     #=============================================================================
     #loading labware
     #=============================================================================
    media_reservoir = protocol.load_labware(
        GUI_CONFIG["RESERVOIR_LABWARE"],
        GUI_CONFIG["MEDIA_RESERVOIR_SLOT"],
        label="stock media reservoir",
    )

    combined_reservoir = protocol.load_labware(
        GUI_CONFIG["RESERVOIR_LABWARE"],
        GUI_CONFIG["COMBINED_RESERVOIR_SLOT"],
        label="combined media reservoir",
    )

    source_plate = protocol.load_labware(
        GUI_CONFIG["PLATE_LABWARE"],
        GUI_CONFIG["SOURCE_PLATE_SLOT"],
        label="previous generation plate",
    )

    step_1_plate = protocol.load_labware(
        GUI_CONFIG["PLATE_LABWARE"],
        GUI_CONFIG["STEP_1_DESTINATION_PLATE_SLOT"],
        label="carbon step 1 plate",
    )

    step_2_plate = protocol.load_labware(
        GUI_CONFIG["PLATE_LABWARE"],
        GUI_CONFIG["STEP_2_DESTINATION_PLATE_SLOT"],
        label="carbon step 2 plate",
    )

    normalization_plate = protocol.load_labware(
        GUI_CONFIG["NORMALIZATION_PLATE_LABWARE"],
        GUI_CONFIG["NORMALIZATION_PLATE_SLOT"],
        label="96-well parent normalization plate",
    )

    multi_tip_rack = protocol.load_labware(
        GUI_CONFIG["MULTI_TIP_LABWARE"],
        GUI_CONFIG["MULTI_TIP_SLOT"],
        label="p300 multi tips 1",
    )

    multi_tip_rack_2 = protocol.load_labware(
        GUI_CONFIG["MULTI_TIP_LABWARE"],
        GUI_CONFIG["MULTI_TIP_SLOT_2"],
        label="p300 multi tips 2",
    )

    multi_tip_rack_3 = protocol.load_labware(
        GUI_CONFIG["MULTI_TIP_LABWARE"],
        GUI_CONFIG["MULTI_TIP_SLOT_3"],
        label="p300 multi tips 3",
    )

    single_tip_rack = protocol.load_labware(
        GUI_CONFIG["SINGLE_TIP_LABWARE"],
        GUI_CONFIG["SINGLE_TIP_SLOT"],
        label="p300 single tips",
    )

    p300_multi = protocol.load_instrument(
        GUI_CONFIG["MULTI_PIPETTE_NAME"],
        GUI_CONFIG["MULTI_MOUNT"],
        tip_racks=[
            multi_tip_rack,
            multi_tip_rack_2,
            multi_tip_rack_3,
        ],
    )

    p300_single = protocol.load_instrument(
        GUI_CONFIG["SINGLE_PIPETTE_NAME"],
        GUI_CONFIG["SINGLE_MOUNT"],
        tip_racks=[single_tip_rack],
    )

    # PHASE 1: prepare combined media reservoirs.
    prepare_media_reservoirs(
        media_reservoir,
        combined_reservoir,
        p300_multi,
        carbon_step_1_volumes,
        carbon_step_2_volumes,
        substrate_1_only_volumes,
    )

    # PHASE 2: prepare the parent normalization columns.
    parent_OD_normalisation(
        source_plate,
        normalization_plate,
        media_reservoir,
        p300_single,
        p300_multi,
    )

    # PHASE 3: add substrate media to both destination plates
    # using one p300 multi tip.
    p300_multi.pick_up_tip()

    add_media_to_destination_plate(
        step_1_plate,
        combined_reservoir,
        media_reservoir,
        p300_multi,
        p300_single,
        "CARBON_STEP_1",
       
    )
        
    add_media_to_destination_plate(
        step_2_plate,
        combined_reservoir,
        media_reservoir,
        p300_multi,
        p300_single,
        "CARBON_STEP_2",
    
    )

    p300_multi.drop_tip()

    # PHASE 4: add SUBSTRATE_1-only positive-control media
    # to both destination plates.
    add_positive_control_media(
        step_1_plate,
        step_2_plate,
        combined_reservoir,
        p300_single,
    )

    # PHASE 5: mix each normalization column once and use
    # one fresh p300 multi tip for both destination plates.
    transfer_normalized_parents_to_both_plates(
        step_1_plate,
        step_2_plate,
        normalization_plate,
        p300_multi,
    )

    # PHASE 6: add normalized parent cells to positive controls
    # on both plates.
    transfer_positive_control_cells_to_both_plates(
        step_1_plate,
        step_2_plate,
        normalization_plate,
        p300_single,
    )
    # PHASE 7: Program pauses to allow user to incubate the plate over night
    protocol.pause(
        "Carbon step-1 volumes: {}\n"
        "Carbon step-2 volumes: {}\n"
        "SUBSTRATE_1-only volumes: {}\n"
        "Incubate both plates, measure OD600, select the next parents, "
        "and update GUI_CONFIG before pressing Resume.".format(
            json.dumps(carbon_step_1_volumes, sort_keys=True),
            json.dumps(carbon_step_2_volumes, sort_keys=True),
            json.dumps(substrate_1_only_volumes, sort_keys=True),
        )
    )
