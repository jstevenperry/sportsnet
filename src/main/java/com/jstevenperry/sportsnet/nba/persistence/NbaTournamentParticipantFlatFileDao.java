/*
 * Copyright 2015-2021, James Steven Perry. All rights reserved.
 */

package com.jstevenperry.sportsnet.nba.persistence;

import com.jstevenperry.sportsnet.framework.persistence.AbstractTournamentParticipantCsvDao;
import com.jstevenperry.sportsnet.framework.util.AbstractNetworkUtils;
import com.jstevenperry.sportsnet.nba.config.SportsnetProperties;
import com.jstevenperry.sportsnet.nba.model.NbaSeasonData;

public class NbaTournamentParticipantFlatFileDao extends AbstractTournamentParticipantCsvDao<NbaSeasonData> {

    private final SportsnetProperties sportsnetProperties;

    public NbaTournamentParticipantFlatFileDao(final AbstractNetworkUtils networkUtils, final SportsnetProperties sportsnetProperties) {
        super(networkUtils, sportsnetProperties);
        this.sportsnetProperties = sportsnetProperties;
    }

    @Override
    protected String[][] getDataFileNames() {
        return new String[][]{
                {"2008", "2008-09-Playoff-Participant-ALL.csv"},
                {"2009", "2009-10-Playoff-Participant-ALL.csv"},
                {"2010", "2010-11-Playoff-Participant-ALL.csv"},
                {"2011", "2011-12-Playoff-Participant-ALL.csv"},
                {"2012", "2012-13-Playoff-Participant-ALL.csv"},
                {"2013", "2013-14-Playoff-Participant-ALL.csv"},
                {"2014", "2014-15-Playoff-Participant-ALL.csv"},
                {"2015", "2015-16-Playoff-Participant-ALL.csv"},
                {"2016", "2016-17-Playoff-Participant-ALL.csv"},
                {"2017", "2017-18-Playoff-Participant-ALL.csv"},
                {"2018", "2018-19-Playoff-Participant-ALL.csv"},
                {"2019", "2019-20-Playoff-Participant-ALL.csv"},
                {"2020", "2020-21-Playoff-Participant-ALL.csv"},
                {"2021", "2021-22-Playoff-Participant-ALL.csv"},
                {"2022", "2022-23-Playoff-Participant-ALL.csv"},
        };
    }

    @Override
    protected String getSportsSpecificUrl() {
        return sportsnetProperties.getSportsnetNbaUri();
    }

    @Override
    public Integer getNumberOfOutputs() {
        return 6;
    }
}
